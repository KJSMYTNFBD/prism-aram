"""最近幾場戰績：從英雄聯盟客戶端的本機 API 讀（只用 GET），存一份在本機，客戶端沒開時也看得到上次的。

資料：/lol-match-history/v1/products/lol/current-summoner/matches —— 只有自己的資料
（英雄、勝負、KDA、裝備、海克斯 playerAugment1~6、傷害等），不含其他玩家的名字。
海克斯大亂鬥專用的裝備（22xxxx、12xxxx）與新海克斯不在主要資料裡時，用 CommunityDragon 的名稱與圖示補。
"""
from __future__ import annotations

import json
import logging
import threading
import time
from datetime import datetime

import requests

from . import recommend as R
from .game import MODE_NAMES
from .paths import USER

log = logging.getLogger("history")
FILE = USER / "history.json"
CD_DIR = USER / "cdragon"
CD = "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global"
KEEP = 40            # 存最近幾場（個人頁統計用）；大廳只顯示前 LOBBY 場
LOBBY = 5
QUEUE_NAMES = {2400: "海克斯大亂鬥", 450: "隨機單中", 420: "單雙積分", 440: "彈性積分", 400: "一般選角",
               430: "一般盲選", 490: "快速對戰", 1700: "鬥魂競技場", 1900: "阿福快打", 900: "阿福快打"}
_RARITY = {"kSilver": "silver", "kGold": "gold", "kPrismatic": "prismatic"}


def _cd_icon(path: str | None) -> str | None:
    return f"{CD}/default/" + path.replace("/lol-game-data/assets/", "").lower() if path else None


class CdFallback:
    """主要資料裡沒有的裝備／海克斯：用 CommunityDragon（繁中）補名稱與圖示。一天更新一次。"""

    def __init__(self) -> None:
        self.items: dict[int, dict] = {}
        self.augs: dict[int, dict] = {}
        self._lock = threading.Lock()

    def ensure(self) -> None:
        with self._lock:
            if self.items and self.augs:
                return
            CD_DIR.mkdir(parents=True, exist_ok=True)
            for name, url in (("items", f"{CD}/zh_tw/v1/items.json"), ("augs", f"{CD}/zh_tw/v1/cherry-augments.json")):
                f = CD_DIR / f"{name}.json"
                if not f.exists() or time.time() - f.stat().st_mtime > 86400:
                    try:
                        f.write_bytes(requests.get(url, timeout=20).content)
                    except Exception as e:
                        log.warning("CommunityDragon %s 下載失敗：%s", name, e)
                try:
                    rows = json.loads(f.read_text(encoding="utf-8"))
                except Exception:
                    continue
                if name == "items":
                    self.items = {r["id"]: {"name": r.get("name", ""), "icon": _cd_icon(r.get("iconPath"))} for r in rows}
                else:
                    self.augs = {r["id"]: {"name": (r.get("nameTRA") or "").strip()
                                           or ("五殺樂團" if "Pentakill" in (r.get("augmentNameId") or "") else "？"),
                                           "icon": _cd_icon(r.get("augmentSmallIconPath") or r.get("augmentLargeIconPath")),
                                           "rarity": _RARITY.get(r.get("rarity"), "")} for r in rows}


CDF = CdFallback()


def _item(iid: int) -> dict:
    it = R.item_brief(iid)
    if not it.get("icon"):
        fb = CDF.items.get(iid) or {}
        it = {**it, "name": it.get("name") or fb.get("name", ""), "icon": fb.get("icon")}
    return {"id": iid, "name": it.get("name", ""), "icon": it.get("icon")}


def _aug(aid: int) -> dict:
    a = R.aug_brief(aid)
    if not a.get("icon"):
        fb = CDF.augs.get(aid) or {}
        a = {**a, "name": fb.get("name", "？"), "icon": fb.get("icon"), "rarity": fb.get("rarity", "")}
    return {"id": aid, "name": a["name"], "icon": a.get("icon"), "rarity": a.get("rarity", "")}


def _champ(cid: int) -> dict:
    c = R.champ_brief(cid) or {}
    return {"id": cid, "name": c.get("name", f"#{cid}"), "icon": c.get("icon")}


def summarize(g: dict) -> dict | None:
    p = (g.get("participants") or [{}])[0]
    st = p.get("stats") or {}
    if not st:
        return None
    ts = g.get("gameCreation") or 0
    if not ts and g.get("gameCreationDate"):
        try:
            ts = int(datetime.fromisoformat(g["gameCreationDate"].replace("Z", "+00:00")).timestamp() * 1000)
        except ValueError:
            ts = 0
    k, d, a = st.get("kills", 0), st.get("deaths", 0), st.get("assists", 0)
    return {
        "id": g.get("gameId"),
        "queue": QUEUE_NAMES.get(g.get("queueId"), MODE_NAMES.get(g.get("gameMode"), g.get("gameMode", ""))),
        "at": ts, "duration": int(g.get("gameDuration") or 0),
        "remake": bool(st.get("gameEndedInEarlySurrender")),
        "win": bool(st.get("win")),
        "champion": _champ(p.get("championId", 0)),
        "level": st.get("champLevel", 0),
        "kda": [k, d, a], "ratio": round((k + a) / max(1, d), 2),
        "items": [_item(st[f"item{i}"]) for i in range(6) if st.get(f"item{i}")],
        "trinket": _item(st["item6"]) if st.get("item6") else None,
        "augments": [_aug(st[f"playerAugment{i}"]) for i in range(1, 7) if st.get(f"playerAugment{i}")],
        "stats": {
            "dmg": st.get("totalDamageDealtToChampions", 0), "taken": st.get("totalDamageTaken", 0),
            "mitigated": st.get("damageSelfMitigated", 0), "heal": st.get("totalHeal", 0),
            "gold": st.get("goldEarned", 0), "cs": st.get("totalMinionsKilled", 0) + st.get("neutralMinionsKilled", 0),
            "multi": st.get("largestMultiKill", 0), "spree": st.get("largestKillingSpree", 0),
            "cc": st.get("timeCCingOthers", 0),
        },
    }


class MatchHistory:
    def __init__(self) -> None:
        self.matches: list[dict] = []
        self.updated_at = 0.0
        self._busy = False
        try:
            d = json.loads(FILE.read_text(encoding="utf-8"))
            self.matches, self.updated_at = d.get("matches", []), d.get("updatedAt", 0.0)
        except Exception:
            pass

    def view(self) -> dict | None:
        if not self.matches:
            return None
        top = self.matches[:LOBBY]
        ms = [m for m in top if not m.get("remake")]
        return {"matches": top, "updatedAt": self.updated_at,
                "wins": sum(m["win"] for m in ms), "losses": sum(not m["win"] for m in ms)}

    def profile(self) -> dict:
        """個人頁：最近幾十場的統計（只算自己的勝敗、KDA、常用英雄；海克斯只算選了幾次，不算勝率）。"""
        allm = [m for m in self.matches if not m.get("remake")]
        may = [m for m in allm if m.get("queue") == QUEUE_NAMES[2400]]
        use = may or allm
        n = len(use)
        out = {"scope": "mayhem" if may else "all", "n": n, "updatedAt": self.updated_at, "matches": self.matches}
        if not n:
            return out
        wins = sum(m["win"] for m in use)
        k, d, a = (sum(m["kda"][i] for m in use) / n for i in range(3))
        champs: dict[int, dict] = {}
        for m in use:
            c = champs.setdefault(m["champion"]["id"], {**m["champion"], "n": 0, "wins": 0, "k": 0, "d": 0, "a": 0})
            c["n"] += 1
            c["wins"] += m["win"]
            for i, x in enumerate("kda"):
                c[x] += m["kda"][i]
        top = sorted(champs.values(), key=lambda c: (-c["n"], -c["wins"]))[:6]
        for c in top:
            c["kda"] = [round(c.pop(x) / c["n"], 1) for x in "kda"]
        augs: dict[int, dict] = {}
        for m in use:
            for x in m.get("augments") or []:
                if x.get("id"):
                    augs.setdefault(x["id"], {**x, "n": 0})["n"] += 1
        streak = 0
        for m in use:
            if m["win"] != use[0]["win"]:
                break
            streak += 1
        best = max(use, key=lambda m: (m["ratio"], m["stats"]["dmg"]))
        out.update({
            "wins": wins, "wr": wins / n, "kda": [round(k, 1), round(d, 1), round(a, 1)],
            "ratio": round((k + a) / max(d, 1), 2),
            "dmg": round(sum(m["stats"]["dmg"] for m in use) / n),
            "multi": {str(i): sum(1 for m in use if m["stats"]["multi"] >= i) for i in (3, 4, 5)},
            "recent": [m["win"] for m in use[:20]],
            "streak": (streak if use[0]["win"] else -streak) if streak >= 2 else 0,
            "champions": top,
            "augments": sorted(augs.values(), key=lambda x: -x["n"])[:8],
            "best": best["id"],
        })
        return out

    def refresh_async(self, lcu, done=None) -> None:
        if self._busy:
            return
        self._busy = True

        def run():
            try:
                if self.refresh(lcu) and done:
                    done()
            except Exception:
                log.exception("讀取戰績失敗")
            finally:
                self._busy = False
        threading.Thread(target=run, daemon=True, name="match-history").start()

    def refresh(self, lcu) -> bool:
        """讀最近的對戰（只算配對到的正式對局，不含自訂房間），有變才回傳 True。"""
        data = lcu.get("/lol-match-history/v1/products/lol/current-summoner/matches?begIndex=0&endIndex=49", timeout=10)
        games = ((data or {}).get("games") or {}).get("games")
        if games is None:
            return False
        CDF.ensure()
        games = sorted((g for g in games if g.get("gameType") == "MATCHED_GAME"),
                       key=lambda g: g.get("gameId") or 0, reverse=True)
        out = [m for m in (summarize(g) for g in games[:KEEP]) if m]
        self.updated_at = time.time()
        changed = [m["id"] for m in out] != [m["id"] for m in self.matches] or out != self.matches
        self.matches = out
        try:
            FILE.write_text(json.dumps({"matches": out, "updatedAt": self.updated_at}, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass
        if changed:
            log.info("戰績更新：最近 %d 場", len(out))
        return changed
