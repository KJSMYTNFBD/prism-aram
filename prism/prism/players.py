"""其他玩家的近期戰績（房間／選角的隊友、載入畫面的 10 個人）。

資料：英雄聯盟客戶端本機 API（只用 GET）
  /lol-match-history/v1/products/lol/{puuid}/matches —— 跟客戶端裡點別人頭像看戰績是同一個來源。
只在本機顯示，不存檔、不上傳；Discord 狀態不會帶到其他人的名字。
不算任何海克斯的勝率（Riot 規範不允許），只有玩家本身的勝敗與 KDA。
"""
from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

log = logging.getLogger("players")

TTL = 600            # 同一個人 10 分鐘內不重查
RETRY = 3            # 查失敗的話 3 秒後再試；連續失敗 3 次才顯示「查不到」
LAST = 10            # 勝敗格子顯示最近幾場


class PlayerStats:
    def __init__(self, on_change=None) -> None:
        self.on_change = on_change
        self._raw: dict[str, tuple[float, list | None]] = {}     # puuid -> (查詢時間, 對局清單；None = 查失敗)
        self._busy: set[str] = set()
        self._fails: dict[str, int] = {}
        self._lock = threading.Lock()
        # 客戶端一次只認真處理幾個請求，同時丟太多只會在後面排隊逾時
        self._pool = ThreadPoolExecutor(max_workers=3, thread_name_prefix="players")

    def request(self, lcu, puuids) -> None:
        """在背景查還沒有（或過期）的人；查完一個就通知介面更新。"""
        now = time.time()
        with self._lock:
            todo = []
            for p in puuids:
                if not p or p in self._busy:
                    continue
                t, games = self._raw.get(p, (0, None))
                if now - t < (TTL if games is not None else RETRY * (1 + self._fails.get(p, 0))):
                    continue
                self._busy.add(p)
                todo.append(p)
        for p in todo:
            self._pool.submit(self._fetch, lcu, p)

    def _fetch(self, lcu, puuid: str) -> None:
        games = None
        try:
            d = lcu.get_quiet(f"/lol-match-history/v1/products/lol/{puuid}/matches?begIndex=0&endIndex=19")
            if isinstance(d, dict):
                games = (d.get("games") or {}).get("games") or []
        except Exception as e:
            log.warning("戰績查詢失敗：%s", e)
        with self._lock:
            self._raw[puuid] = (time.time(), games)
            self._fails[puuid] = 0 if games is not None else self._fails.get(puuid, 0) + 1
            self._busy.discard(puuid)
        if self.on_change:
            self.on_change()

    def games(self, puuid: str) -> list | None:
        with self._lock:
            return (self._raw.get(puuid) or (0, None))[1]

    def summary(self, puuid: str, queue: int | None, champion_id: int | None) -> dict | None:
        """None = 還在查。"""
        with self._lock:
            t, games = self._raw.get(puuid, (0, None))
            if not t:
                return None
        if games is None:
            return {"error": True} if self._fails.get(puuid, 0) >= 5 else None
        return summarize(games, queue, champion_id)


def summarize(games: list, queue: int | None, champion_id: int | None) -> dict:
    rows = []
    for g in games:
        p = (g.get("participants") or [{}])[0]
        s = p.get("stats") or {}
        rows.append({"id": g.get("gameId", 0), "queue": g.get("queueId"), "champ": p.get("championId"),
                     "win": bool(s.get("win")), "remake": bool(s.get("gameEndedInEarlySurrender")),
                     "k": s.get("kills", 0), "d": s.get("deaths", 0), "a": s.get("assists", 0),
                     "custom": g.get("gameType") != "MATCHED_GAME"})
    rows = [r for r in rows if not r["custom"]]
    rows.sort(key=lambda r: r["id"], reverse=True)              # 新的在前
    same = [r for r in rows if queue and r["queue"] == queue]
    scope = "same" if same else "all"
    use = [r for r in (same or rows) if not r["remake"]]
    n = len(use)
    wins = sum(r["win"] for r in use)
    streak = 0
    for r in use:
        if r["win"] != use[0]["win"]:
            break
        streak += 1
    k, d, a = (sum(r[x] for r in use) / n if n else 0 for x in "kda")
    mine = [r for r in use if champion_id and r["champ"] == champion_id]
    return {
        "scope": scope, "n": n, "wins": wins, "wr": wins / n if n else None,
        "kda": [round(k, 1), round(d, 1), round(a, 1)], "ratio": round((k + a) / max(d, 1), 2) if n else None,
        "recent": [r["win"] for r in use[:LAST]],
        "streak": (streak if use[0]["win"] else -streak) if n and streak >= 2 else 0,
        "champ": {"n": len(mine), "wins": sum(r["win"] for r in mine)} if champion_id else None,
    }
