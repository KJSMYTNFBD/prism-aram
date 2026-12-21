"""中樞：整合遊戲狀態、海克斯辨識、推薦，組成介面要的 view；有變化就通知介面。"""
from __future__ import annotations

import json
import logging
import threading
import time

import requests

from . import recommend as R
from .data import DATASET
from .game import MODE_NAMES, Lcu, alias_of, fetch_live, fetch_playerlist, live_port_open, me_of
from .history import MatchHistory
from .players import PlayerStats
from .settings import SETTINGS_STORE, THEMES

log = logging.getLogger("hub")


GAME_PHASES = ("GameStart", "InProgress", "Reconnect", "WaitingForStats", "PreEndOfGame")


class Hub:
    def __init__(self, tracker=None, mock: str | None = None) -> None:
        self.tracker = tracker
        self.mock = mock
        self.lcu = Lcu()
        self.discord = None
        self.view: dict = {}
        self.version = 0
        self.cond = threading.Condition()
        self._ddragon = "15.24.1"
        self._last_json = ""
        self._phase = "None"
        self._next_lcu = 0.0
        self._mock_fix: dict[int, int] = {}
        self._cs = None
        self._live_ok = False
        self._next_live_probe = 0.0
        self._ocr_active_at = 0.0
        self._wake = threading.Event()
        self._live_due = 0.0
        self._last_game = None
        self.history = MatchHistory()
        self.players = PlayerStats(on_change=self.notify)
        self._roster_src = None         # 房間／選角／載入時要顯示戰績的人（LCU 給的 puuid）
        self._game_roster = None        # 這場兩隊的 puuid（載入畫面開始就有，整場不變）
        self._queue = None
        self._playerlist = None         # 載入畫面時的 Live API 玩家清單（allgamedata 還沒好時用）
        self._hist_due = [0.0]          # 什麼時候要讀戰績：開程式／客戶端連上時一次，對局結束後幾次，平常 10 分鐘一次
        self.me = None                  # 自己的召喚師資料（名字、等級、頭像），個人頁用
        self.lobby = None               # 組隊房間：讀畫面上的名字，找出每個人站哪一面旗幟
        if tracker is not None:
            from .lobby_slots import LobbySlots
            self.lobby = LobbySlots(lambda: tracker.ocr)
            self.lobby.on_change = self.notify
        if tracker is not None:
            tracker.on_change = self.notify     # 海克斯狀態一變（例如點了卡）就立刻重算、推給浮層

    def fix_pick(self, index: int, aid: int) -> bool:
        """主視窗手動補正第 index 個海克斯。"""
        if self.tracker is not None:
            ok = self.tracker.set_pick(index, aid)
        elif self.mock and aid in DATASET.augments:
            self._mock_fix[index] = aid
            ok = True
        else:
            ok = False
        self._tick(force=True)
        return ok

    # ------------------------------------------------------------ public
    def start(self) -> None:
        threading.Thread(target=self._loop, daemon=True, name="hub").start()
        threading.Thread(target=self._fetch_ddragon, daemon=True).start()

    def wait(self, since: int, timeout: float = 15) -> int:
        with self.cond:
            self.cond.wait_for(lambda: self.version != since, timeout=timeout)
            return self.version

    def demo_view(self) -> dict:
        """Discord 測試用的假對局 view（不影響目前畫面）。"""
        h = Hub(mock="demo4")
        h._ddragon = self._ddragon
        h._tick(force=True)
        return {**h.view, "ddragon": self._ddragon}

    def _refresh_me(self) -> None:
        d = self.lcu.get("/lol-summoner/v1/current-summoner")
        if isinstance(d, dict) and d.get("puuid"):
            self.me = {"name": d.get("gameName") or d.get("displayName") or "", "tag": d.get("tagLine") or "",
                       "level": d.get("summonerLevel") or 0, "progress": d.get("percentCompleteForNextLevel") or 0,
                       "icon": f"https://ddragon.leagueoflegends.com/cdn/{self._ddragon}/img/profileicon/{d.get('profileIconId', 29)}.png"}

    def profile(self) -> dict:
        """個人頁：自己的資料＋最近幾十場統計。"""
        return {"me": self.me, **self.history.profile()}

    def player_games(self, puuid: str) -> dict:
        """某個玩家最近的對戰明細（這場的人、房間裡的人；資料是查戰績時已經拿到的，不會多問客戶端）。"""
        from .history import summarize
        if self.mock:
            import random
            ms = [m for m in self.history.matches]
            random.Random(puuid).shuffle(ms)
            return {"matches": ms[:10]}
        games = self.players.games(puuid)
        if games is None:
            return {"matches": None}
        games = sorted((g for g in games if g.get("gameType") == "MATCHED_GAME"), key=lambda g: g.get("gameId") or 0, reverse=True)
        return {"matches": [m for m in (summarize(g) for g in games[:20]) if m]}

    def notify(self) -> None:
        """其他執行緒用：叫 hub 迴圈馬上跑一輪（不在呼叫者的執行緒裡做事）。"""
        self._wake.set()

    def poke(self) -> None:
        """設定改變等外部事件：立即重算。"""
        self._tick(force=True)

    # ------------------------------------------------------------ loop
    def _fetch_ddragon(self) -> None:
        try:
            self._ddragon = requests.get("https://ddragon.leagueoflegends.com/api/versions.json", timeout=10).json()[0]
        except Exception:
            pass

    def _loop(self) -> None:
        while True:
            try:
                self._tick()
            except Exception:
                log.exception("hub tick failed")
            self._wake.wait(0.5)        # 平常 0.5 秒一輪；海克斯狀態一變就提早醒來
            self._wake.clear()

    def _tick(self, force: bool = False) -> None:
        if self.mock:
            from .mock import mock_inputs
            game, champ_select, phase, aug = mock_inputs(self.mock)
            if aug and self._mock_fix:
                picks = list(aug["picks"])
                for i, a in self._mock_fix.items():
                    while len(picks) <= i:
                        picks.append(None)
                    picks[i] = a
                aug = {**aug, "picks": picks}
        else:
            now = time.time()
            # 1) 客戶端狀態（讀 lockfile＋一個本機 GET）：平常每 2 秒；房間／列隊／接受對戰／選角時每 0.45 秒，
            #    客戶端畫面上的浮層才能跟著畫面切換（例如配對成功跳到選角）馬上換
            if now >= self._next_lcu:
                prev = self._phase
                self._phase = self.lcu.phase()
                fast = self._phase in ("Lobby", "Matchmaking", "ReadyCheck", "ChampSelect")
                self._next_lcu = now + (0.45 if fast else 2)
                self._cs = self.lcu.champ_select() if self._phase == "ChampSelect" else None
                if self._phase != prev:
                    self._queue = self.lcu.queue_id() if self._phase not in ("None",) else None
                self._update_roster()
                if prev in GAME_PHASES and self._phase not in GAME_PHASES or self._phase == "EndOfGame" != prev:
                    self._hist_due = [now + 3, now + 20, now + 60]     # 剛打完：戰績要幾秒到一分鐘才出現
                elif prev == "None" and self._phase != "None":
                    self._hist_due = [now]                             # 客戶端剛開
                if self._hist_due and now >= self._hist_due[0] and self.lcu.base and self._phase not in GAME_PHASES:
                    self._hist_due.pop(0)
                    if not self._hist_due:
                        self._hist_due = [now + 600]
                    self.history.refresh_async(self.lcu, self.notify)
                    self._refresh_me()
            # 2) 對局資料：客戶端說在遊戲中、或上次還抓得到時才每 0.5 秒問；
            #    其他時候每 3 秒用 0.15 秒的連線測試看一下（客戶端沒開、中途開程式也抓得到）
            in_game_phase = self._phase in ("InProgress", "Reconnect", "GameStart", "WaitingForStats")
            if self._live_ok and now < self._live_due:
                game = self._last_game          # 被提早叫醒（海克斯狀態變了）：對局資料沿用，不再問一次
            else:
                game = None
                if self._live_ok or ((in_game_phase or now >= self._next_live_probe) and live_port_open()):
                    game = fetch_live()
                if not game and not in_game_phase:
                    self._next_live_probe = max(self._next_live_probe, now + 3)
                self._live_ok = game is not None
                self._last_game, self._live_due = game, now + 0.45
            if self.tracker:
                self.tracker.update_game(game)
                # OCR 引擎：進選角或遊戲中才載入，離開遊戲 3 分鐘後釋放（省記憶體）
                in_lobby = self._phase in ("Lobby", "Matchmaking") and SETTINGS_STORE.get("roster")
                if game or in_lobby or self._phase in ("ChampSelect", "GameStart", "InProgress", "Reconnect"):
                    self._ocr_active_at = now
                    self.tracker.prepare()
                elif now - self._ocr_active_at > 180:
                    self.tracker.release()
            aug = self.tracker.snapshot() if self.tracker else None
            phase = "InProgress" if game else self._phase
            champ_select = self._cs if phase == "ChampSelect" else None
        view = self._build(game, champ_select, phase, aug)
        js = json.dumps(view, ensure_ascii=False, sort_keys=True)
        if js != self._last_json or force:
            self._last_json = js
            with self.cond:
                self.version += 1
                view["v"] = self.version
                self.view = view
                self.cond.notify_all()

    def _update_roster(self) -> None:
        """房間（組隊）、選角（隊友）、載入畫面（10 個人）：決定要查誰的戰績，在背景開始查。"""
        ph, src = self._phase, None
        if ph in ("GameStart", "InProgress", "Reconnect"):
            if not self._game_roster:
                self._game_roster = self.lcu.game_roster()
            gr = self._game_roster
            if gr:
                src = {"stage": "game", "queue": gr.get("queue") or self._queue, "teams": gr["teams"]}
                # 戰績有快取（10 分鐘內不重查）；中途才開稜鏡也查得到。主視窗整場都會列出這場的人
                lg = self._last_game
                self.players.request(self.lcu, [p["puuid"] for t in gr["teams"] for p in t])
                # 名字：用 puuid 問客戶端（有快取），之後用名字對到載入畫面的卡片 —— 換過英雄也不會對錯
                for p in (p for t in gr["teams"] for p in t):
                    if "name" not in p:
                        n, tag = self.lcu.name_of(p["puuid"])
                        if n:
                            p["name"], p["tag"] = n, tag
                if not lg or float((lg.get("gameData") or {}).get("gameTime", 0)) < 0.5:
                    if not (lg and lg.get("allPlayers")):
                        self._playerlist = fetch_playerlist() or self._playerlist
        else:
            self._game_roster = None
            self._playerlist = None
            team = None
            if ph == "ChampSelect" and self._cs:
                team = self._cs.get("team") or []
                stage = "champselect"
            elif ph in ("Lobby", "Matchmaking"):        # 列隊中也還是房間畫面
                team = self.lcu.lobby_members()
                stage = "lobby"
            if team:
                for p in team:
                    if not p["name"] and p.get("puuid"):
                        p["name"], p["tag"] = self.lcu.name_of(p["puuid"])
                src = {"stage": stage, "queue": self._queue, "teams": [team]}
                self.players.request(self.lcu, [p["puuid"] for p in team if p.get("puuid")])
        if self.lobby is not None and ph != "ReadyCheck":    # 接受對戰的視窗跳出來：先藏，但記住誰站哪（拒絕／逾時回來馬上顯示）
            on = src and src["stage"] == "lobby" and SETTINGS_STORE.get("roster")
            self.lobby.set_members({p["puuid"]: p["name"] for p in src["teams"][0] if p.get("puuid") and p.get("name")} if on else {})
        self._roster_src = src

    def _roster(self, game) -> dict | None:
        if not SETTINGS_STORE.get("roster"):
            return None
        if self.mock:
            from .mock import mock_roster
            r = mock_roster(self.mock)
            if not r:
                return None
            for t in r["teams"]:
                for p in t:
                    p["champion"] = R.champ_brief(p.pop("championId")) if p.get("championId") else None
            return r
        src = self._roster_src
        if not src:
            return None
        q = src.get("queue")
        if src["stage"] == "game":
            # 已經進到遊戲：遊戲畫面上的卡片收起來（浮層只在 stage=loading 時拿到 roster），主視窗繼續列出這場的人
            ingame = bool(game and float((game.get("gameData") or {}).get("gameTime", 0)) >= 0.5)
            flat = [p for t in src["teams"] for p in t]
            by_name = {(p.get("name") or "").casefold(): p for p in flat if p.get("name")}
            by_champ = {p["championId"]: p for p in flat}
            players = (game or {}).get("allPlayers") or self._playerlist
            if not players:
                return None             # 不知道卡片順序時不顯示（寧可不顯示，也不要放錯人）
            # 載入畫面卡片的順序＝Live API 的玩家順序（ORDER 上排、CHAOS 下排），名字也用它的
            me_id = ((game or {}).get("activePlayer") or {}).get("riotId") or self.lcu.my_riot_id()
            teams = [[], []]
            for p in players:
                c = DATASET.champion_by_alias(alias_of(p))
                nm = (p.get("riotIdGameName") or (p.get("riotId") or "").split("#")[0]).casefold()
                # 先用名字對（交換過英雄也不會錯），對不到才用英雄
                src_p = by_name.get(nm) or (by_champ.get(c["id"]) if c else None)
                rid = p.get("riotId") or p.get("summonerName") or ""
                teams[0 if p.get("team") == "ORDER" else 1].append({
                    "puuid": (src_p or {}).get("puuid", ""), "championId": c["id"] if c else 0,
                    "name": p.get("riotIdGameName") or rid.split("#")[0], "tag": p.get("riotIdTagLine") or "",
                    "me": bool(me_id) and rid == me_id})
            stage = "game" if ingame else "loading"
        else:
            teams, stage = src["teams"], src["stage"]
        slots = self.lobby.slots if stage == "lobby" and self.lobby is not None else {}
        out = [[{"name": p["name"], "tag": p.get("tag", ""), "me": p.get("me", False), "hidden": p.get("hidden", False),
                 "puuid": "" if p.get("hidden") else p.get("puuid") or "",
                 "slot": slots.get(p.get("puuid")),
                 "champion": R.champ_brief(p["championId"]) if p.get("championId") else None,
                 "stats": None if p.get("hidden") else self.players.summary(p["puuid"], q, p.get("championId")) if p.get("puuid") else {"error": True}}
                for p in t] for t in teams]
        return {"stage": stage, "queue": q, "teams": out}

    # ------------------------------------------------------------ view
    def _build(self, game, champ_select, phase, aug) -> dict:
        st = SETTINGS_STORE.data
        view = {
            "phase": {"InProgress": "ingame", "ChampSelect": "champselect"}.get(
                phase, "offline" if phase == "None" and not (self.lcu.base and not self.mock) else "lobby"),
            "settings": dict(st), "themes": THEMES, "ddragon": self._ddragon,
            "data": {"version": DATASET.version, "patch": DATASET.patch, "updatedAt": DATASET.updated_at},
            "game": None, "champSelect": None, "augments": None, "history": self.history.view(),
            "roster": self._roster(game),
        }
        cid = None
        if game:
            me = me_of(game)
            act = game.get("activePlayer", {})
            gd = game.get("gameData", {})
            c = DATASET.champion_by_alias(alias_of(me))
            cid = c["id"] if c else None
            champ = R.champ_brief(cid) if cid else {"name": me.get("championName", "?"), "alias": alias_of(me)}
            sc = me.get("scores", {})
            items = [R.item_brief(i["itemID"]) for i in me.get("items", []) if i.get("slot", 9) < 6]
            view["game"] = {
                "mode": gd.get("gameMode"), "modeName": MODE_NAMES.get(gd.get("gameMode"), gd.get("gameMode", "")),
                "mayhem": gd.get("gameMode") == "KIWI", "time": float(gd.get("gameTime", 0)),
                "champion": champ, "level": act.get("level", 0), "gold": float(act.get("currentGold", 0)),
                "kda": [sc.get("kills", 0), sc.get("deaths", 0), sc.get("assists", 0)],
                "items": items, "dead": bool(me.get("isDead")),
            }
        if champ_select and champ_select.get("championId"):
            view["champSelect"] = {"champion": R.champ_brief(champ_select["championId"]),
                                   "top": R.top_augments(champ_select["championId"]),
                                   "bench": [b for b in (R.champ_brief(x) for x in champ_select.get("bench", [])) if b]}
        if aug and game and view["game"]["mayhem"]:
            offers = aug.get("offers") or []
            v = R.verdicts(cid, offers) if offers else []
            rarity = next((x["rarity"] for x in v if x), "")
            view["augments"] = {
                "picks": [R.aug_brief(a) if a else {"id": None, "name": "？", "icon": None, "rarity": ""} for a in aug.get("picks", [])],
                "expected": aug.get("expected", 0),
                "offers": v, "slots": aug.get("slots", []), "frame": aug.get("frame"), "rarity": rarity,
                "side": R.side_list(cid, rarity, offers, aug.get("seen", [])) if offers else [],
            }
        if self.discord is not None:
            from .discord_rpc import build_activity
            testing = time.time() < self.discord.test_until
            view["discord"] = {"enabled": st.get("discord"), "connected": self.discord.connected,
                               "testing": int(self.discord.test_until - time.time()) if testing else 0,
                               "preview": build_activity(self.discord.test_view if testing else {**view, "ddragon": self._ddragon})}
        return view
