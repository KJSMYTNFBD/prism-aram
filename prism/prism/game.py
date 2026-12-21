"""遊戲狀態來源（全部唯讀）：
- 對局中：官方 Live Client Data API（127.0.0.1:2999）
- 大廳 / 選角：League Client（LCU）本機 API，只用 GET。
"""
from __future__ import annotations

import base64
import json
import logging
import os
import re
import subprocess
import time
from pathlib import Path

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
log = logging.getLogger("game")

LIVE = "https://127.0.0.1:2999/liveclientdata/allgamedata"
MODE_NAMES = {"KIWI": "海克斯大亂鬥", "ARAM": "隨機單中", "CLASSIC": "召喚峽谷", "CHERRY": "鬥魂競技場",
              "URF": "阿福快打", "PRACTICETOOL": "練習工具"}


_live = requests.Session()        # 重用連線：遊戲中每 0.5 秒一次，不要每次重新做 TLS 握手
_live.verify = False


def live_port_open(timeout: float = 0.15) -> bool:
    """遊戲沒開時，Windows 連到沒人聽的本機 port 要等約 2 秒才失敗；先用很短的連線測試擋掉。"""
    import socket
    try:
        with socket.create_connection(("127.0.0.1", 2999), timeout=timeout):
            return True
    except OSError:
        return False


def fetch_live() -> dict | None:
    try:
        r = _live.get(LIVE, timeout=2)
        if r.status_code != 200:
            return None
        d = r.json()
        return d if "activePlayer" in d else None
    except (requests.RequestException, ValueError):
        return None


def fetch_playerlist() -> list | None:
    """載入畫面時 allgamedata 可能還沒準備好，玩家清單通常已經有了（順序＝載入畫面卡片順序）。"""
    try:
        r = _live.get("https://127.0.0.1:2999/liveclientdata/playerlist", timeout=1.5)
        d = r.json() if r.status_code == 200 else None
        return d if isinstance(d, list) and d else None
    except (requests.RequestException, ValueError):
        return None


def me_of(game: dict) -> dict:
    act = game.get("activePlayer", {})
    me_id = act.get("riotId") or act.get("summonerName")
    return next((p for p in game.get("allPlayers", []) if me_id in (p.get("riotId"), p.get("summonerName"))), {})


def alias_of(player: dict) -> str:
    raw = player.get("rawChampionName", "")
    return raw.split("game_character_displayname_")[-1] if raw else ""


def _install_dirs() -> list[Path]:
    """英雄聯盟安裝資料夾：Riot Client 的安裝清單＋預設位置。"""
    dirs = []
    try:
        f = Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "Riot Games" / "RiotClientInstalls.json"
        data = json.loads(f.read_text(encoding="utf-8"))
        dirs += [Path(p) for p in (data.get("associated_client") or {})]
    except Exception:
        pass
    dirs.append(Path(r"C:\Riot Games\League of Legends"))
    return [d for d in dict.fromkeys(dirs) if d.exists()]


class Lcu:
    """League Client 本機 API（只用 GET）。
    連線資訊從安裝資料夾的 lockfile 讀（客戶端開著才有這個檔）——只是讀一個檔案，
    不用像以前每 10 秒開一次 PowerShell 查程序參數。找不到安裝資料夾時才退回 PowerShell。"""

    def __init__(self) -> None:
        self.base = None
        self.auth = None
        self._next_discover = 0.0
        self._dirs = _install_dirs()
        self._s = requests.Session()
        self._s.verify = False

    def _discover(self) -> bool:
        if time.time() < self._next_discover:
            return False
        if self._dirs:
            self._next_discover = time.time() + 2
            for d in self._dirs:
                try:
                    _, _, port, pw, proto = (d / "lockfile").read_text(encoding="utf-8").strip().split(":")
                except (OSError, ValueError):
                    continue
                self.base = f"{proto}://127.0.0.1:{port}"
                self.auth = "Basic " + base64.b64encode(f"riot:{pw}".encode()).decode()
                return True
            self.base = None
            return False
        self._next_discover = time.time() + 30
        try:
            out = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                 "(Get-CimInstance Win32_Process -Filter \"Name='LeagueClientUx.exe'\").CommandLine"],
                capture_output=True, text=True, timeout=6, creationflags=0x08000000).stdout
        except Exception:
            return False
        port = re.search(r"--app-port=(\d+)", out or "")
        token = re.search(r"--remoting-auth-token=([\w-]+)", out or "")
        if not (port and token):
            self.base = None
            return False
        self.base = f"https://127.0.0.1:{port.group(1)}"
        self.auth = "Basic " + base64.b64encode(f"riot:{token.group(1)}".encode()).decode()
        return True

    def get(self, path: str, timeout: float = 2):
        if not self.base and not self._discover():
            return None
        try:
            r = self._s.get(self.base + path, headers={"Authorization": self.auth}, timeout=timeout)
            return r.json() if r.status_code == 200 else None
        except requests.RequestException:
            self.base = None
            return None

    def get_quiet(self, path: str, timeout: float = 25):
        """背景慢查詢用：逾時不把連線標成斷線（不影響主迴圈）。"""
        if not self.base:
            return None
        try:
            r = self._s.get(self.base + path, headers={"Authorization": self.auth}, timeout=timeout)
            if r.status_code != 200:
                log.info("GET %s → %s %s", path.split("?")[0][-60:], r.status_code, r.text[:120])
            return r.json() if r.status_code == 200 else None
        except (requests.RequestException, ValueError) as e:
            log.info("GET %s 失敗：%s", path.split("?")[0][-60:], type(e).__name__)
            return None

    def phase(self) -> str:
        p = self.get("/lol-gameflow/v1/gameflow-phase")
        return p if isinstance(p, str) else "None"

    def champ_select(self) -> dict | None:
        """選角中：自己的英雄、（隨機單中）板凳上的英雄。"""
        s = self.get("/lol-champ-select/v1/session")
        if not isinstance(s, dict):
            return None
        me = s.get("localPlayerCellId")
        mine = next((p for p in s.get("myTeam", []) if p.get("cellId") == me), {})
        bench = [b.get("championId") for b in s.get("benchChampions", []) if b.get("championId")]
        team = []
        for p in s.get("myTeam", []):
            # 客戶端把名字藏起來（nameVisibilityType 不是 VISIBLE）的人就不查，不幫忙「去匿名」；
            # 但列還是要留著（選角畫面一列一個人，順序要對）
            hidden = p.get("nameVisibilityType") not in (None, "", "VISIBLE") and p.get("cellId") != me
            team.append({"puuid": None if hidden else p.get("puuid") or None, "hidden": hidden,
                         "name": "" if hidden else p.get("gameName") or "", "tag": "" if hidden else p.get("tagLine") or "",
                         "championId": p.get("championId") or p.get("championPickIntent") or 0,
                         "me": p.get("cellId") == me})
        return {"championId": mine.get("championId") or mine.get("championPickIntent") or 0,
                "bench": bench, "benchEnabled": bool(s.get("benchEnabled")), "team": team}

    def game_roster(self) -> dict | None:
        """載入畫面／對局中：兩隊 10 個人的 puuid 與英雄（名字在這裡是空的，名字用 Live API 的）。"""
        s = self.get("/lol-gameflow/v1/session")
        gd = s.get("gameData") if isinstance(s, dict) else None
        if not gd or not (gd.get("teamOne") or gd.get("teamTwo")):
            return None
        teams = [[{"puuid": p.get("puuid") or "", "championId": p.get("championId") or 0}
                  for p in gd.get(t) or []] for t in ("teamOne", "teamTwo")]
        return {"gameId": gd.get("gameId"), "queue": (gd.get("queue") or {}).get("id"), "teams": teams}

    def lobby_members(self) -> list[dict]:
        """組隊房間裡的人。"""
        s = self.get("/lol-lobby/v2/lobby")
        if not isinstance(s, dict):
            return []
        me = (s.get("localMember") or {}).get("puuid")
        return [{"puuid": m["puuid"], "name": m.get("gameName") or m.get("summonerName") or "", "tag": m.get("tagLine") or "",
                 "championId": 0, "me": m["puuid"] == me}
                for m in s.get("members") or [] if m.get("puuid")]

    def name_of(self, puuid: str) -> tuple[str, str]:
        c = self.__dict__.setdefault("_names", {})
        if puuid not in c:
            d = self.get(f"/lol-summoner/v2/summoners/puuid/{puuid}")
            if not isinstance(d, dict):
                return "", ""
            c[puuid] = (d.get("gameName") or d.get("displayName") or "", d.get("tagLine") or "")
        return c[puuid]

    def my_riot_id(self) -> str:
        if "_me" not in self.__dict__:
            d = self.get("/lol-summoner/v1/current-summoner")
            if not isinstance(d, dict):
                return ""
            self._me = f"{d.get('gameName', '')}#{d.get('tagLine', '')}"
        return self._me

    def queue_id(self) -> int | None:
        s = self.get("/lol-gameflow/v1/session")
        q = ((s or {}).get("gameData") or {}).get("queue") if isinstance(s, dict) else None
        return (q or {}).get("id") or None
