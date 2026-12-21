"""測試／預覽用的假資料（python app.py --mock offers|ingame|champselect|offline）。
用的是 2026-12-17 實際那場葵恩的截圖座標與選項。"""
import time

from .data import DATASET

_T0 = time.time()


def _id(name: str) -> int:
    return next((a["id"] for a in DATASET.augments.values() if a["name"] == name), 0)


def _game(level=9, dead=False):
    return {
        "activePlayer": {"riotId": "me#TW2", "level": level, "currentGold": 2050.0},
        "allPlayers": [{"riotId": "me#TW2", "championName": "葵恩", "rawChampionName": "game_character_displayname_Quinn",
                        "isDead": dead, "scores": {"kills": 6, "deaths": 3, "assists": 11},
                        "items": [{"itemID": 6676, "slot": 0}, {"itemID": 3006, "slot": 1}]}],
        "gameData": {"gameMode": "KIWI", "gameTime": 761.0 + int(time.time() - _T0)},
    }


DEMO_PICKS = ["雙刀流", "牙仙", "狂戰士", "把我耍得團團轉"]


def _demo4():
    """Discord 測試用：16 級、4 個海克斯都讀到、四件裝備。"""
    g = _game(16)
    g["activePlayer"]["currentGold"] = 1375.0
    g["allPlayers"][0]["scores"] = {"kills": 11, "deaths": 5, "assists": 19}
    g["allPlayers"][0]["items"] = [{"itemID": i, "slot": n} for n, i in enumerate([6676, 3006, 3031, 3036])]
    aug = {"picks": [_id(n) for n in DEMO_PICKS], "offers": [], "expected": 4, "slots": [],
           "frame": {"w": 2560, "h": 1600}, "seen": []}
    return g, None, "InProgress", aug


def mock_inputs(kind: str):
    if kind == "demo4":
        return _demo4()
    if kind == "offers":
        offers = [_id("牙仙"), _id("後座力"), _id("追求力量")]
        aug = {"picks": [_id("雙刀流")], "offers": offers, "expected": 2,
               "slots": [{"cx": 367, "cy": 321.5}, {"cx": 640, "cy": 321.5}, {"cx": 913, "cy": 321.5}],
               "frame": {"w": 1280, "h": 800}, "seen": offers + [_id("屹立不退"), _id("救贖")]}
        return _game(7, dead=True), None, "InProgress", aug
    if kind == "transmute":
        # 「質變」類海克斯特效預覽：選項裡有質變：稜鏡，已選有質變：金級、質變：大混亂
        offers = [_id("牙仙"), _id("質變：稜鏡"), _id("追求力量")]
        aug = {"picks": [_id("質變：金級"), _id("質變：大混亂")], "offers": offers, "expected": 3,
               "slots": [{"cx": 367, "cy": 321.5}, {"cx": 640, "cy": 321.5}, {"cx": 913, "cy": 321.5}],
               "frame": {"w": 1280, "h": 800}, "seen": offers}
        return _game(11), None, "InProgress", aug
    if kind == "unknown":
        # 第 2 個是「有選但認不出來」，第 3 個（11 級）漏抓 —— 測試主視窗的補登功能
        aug = {"picks": [_id("雙刀流"), None], "offers": [], "expected": 3, "slots": [],
               "frame": {"w": 2560, "h": 1600}, "seen": []}
        return _game(11), None, "InProgress", aug
    if kind == "ingame":
        aug = {"picks": [_id("雙刀流"), _id("牙仙")], "offers": [], "expected": 2, "slots": [],
               "frame": {"w": 2560, "h": 1600}, "seen": []}
        return _game(9), None, "InProgress", aug
    if kind in ("four", "four169"):
        # 場地特性給 4 個選項（2026-12-20 實際那場尤娜拉，2560x1600，卡片中心實測）；four169 = 換算成 1920x1080
        offers = [_id("昇華儀式"), _id("無法掌握"), _id("陰魂不散"), _id("輕舞飛揚")]
        g = _game(3)
        g["allPlayers"][0].update(championName="尤娜拉", rawChampionName="game_character_displayname_Yunara")
        W, H = (2560, 1600) if kind == "four" else (1920, 1080)
        k = H / 1600
        aug = {"picks": [], "offers": offers, "expected": 1,
               "slots": [{"cx": W / 2 + (x - 1280) * k, "cy": 650 * k} for x in (460, 1006, 1552, 2098)],
               "frame": {"w": W, "h": H}, "seen": offers}
        return g, None, "InProgress", aug
    if kind == "loading":
        g = _game(1)
        g["gameData"]["gameTime"] = 0.0194       # 載入畫面時 Live API 已經有回應，但遊戲時間停在這裡
        return g, None, "InProgress", None
    if kind == "champselect":
        return None, {"championId": 133, "bench": [48, 34, 4], "benchEnabled": True}, "ChampSelect", None
    if kind == "lobby":
        return None, None, "Lobby", None
    return None, None, "None", None


# ---------------------------------------------------------------- 其他玩家戰績（假資料）
def _st(n, w, kda, recent, streak=0, champ=None, scope="same"):
    return {"scope": scope, "n": n, "wins": w, "wr": w / n if n else None, "kda": kda,
            "ratio": round((kda[0] + kda[2]) / max(kda[1], 1), 2), "recent": recent, "streak": streak, "champ": champ}


_W, _L = True, False
_ROSTER = [
    [("雪原小魄羅", 143, _st(20, 13, [6.2, 5.1, 18.4], [_W, _W, _W, _L, _W, _L, _W, _W, _L, _W], 3, {"n": 4, "wins": 3})),
     ("晚餐吃什麼", 517, _st(20, 9, [9.8, 8.0, 12.1], [_L, _L, _W, _W, _L, _W, _L, _L, _W, _W], -2, {"n": 0, "wins": 0})),
     ("路過的路人", 72, None),
     ("今天不送頭", 56, _st(18, 12, [11.3, 6.4, 13.0], [_W, _L, _W, _W, _W, _L, _W, _L, _W, _W], 0, {"n": 7, "wins": 5})),
     ("Poro123", 222, _st(3, 1, [7.0, 9.3, 10.0], [_L, _W, _L], 0, {"n": 1, "wins": 0}, scope="all"))],
    [("爛腳選手", 90, _st(20, 7, [5.5, 7.9, 16.6], [_L, _L, _L, _L, _W, _L, _W, _L, _L, _W], -4, {"n": 2, "wins": 0})),
     ("我自己", 804, _st(20, 12, [8.4, 6.0, 15.2], [_W, _W, _L, _W, _L, _W, _W, _L, _W, _L], 2, {"n": 3, "wins": 2})),
     ("藍色小鴨", 236, {"error": True}),
     ("LuckyStar", 17, _st(20, 15, [10.1, 5.2, 11.9], [_W, _W, _W, _W, _W, _L, _W, _W, _L, _W], 5, {"n": 12, "wins": 9})),
     ("雪球大師", 111, _st(20, 10, [3.9, 6.8, 21.5], [_W, _L, _W, _L, _W, _L, _W, _L, _W, _L], 0, {"n": 1, "wins": 1}))],
]


def mock_roster(kind: str):
    if kind == "loading":
        teams, stage = _ROSTER, "loading"
    elif kind == "ingame":
        teams, stage = _ROSTER, "game"
    elif kind == "champselect":
        teams, stage = [_ROSTER[1]], "champselect"
    elif kind == "lobby":
        teams, stage = [_ROSTER[1][:4]], "lobby"
    else:
        return None
    r = {"stage": stage, "queue": 2400, "teams": [[{"name": n, "tag": "TW2", "me": n == "我自己", "championId": c if stage != "lobby" else 0,
                                                     "stats": s} for n, c, s in t] for t in teams]}
    for ti, t in enumerate(r["teams"]):
        for i, p in enumerate(t):
            p["puuid"] = f"mock-{ti}-{i}"
    if stage == "lobby":                # 房間畫面：自己站中間，其他人依序左、右、最左、最右
        order = iter([1, 3, 0, 4])
        for p in r["teams"][0]:
            p["slot"] = 2 if p["me"] else next(order)
    return r
