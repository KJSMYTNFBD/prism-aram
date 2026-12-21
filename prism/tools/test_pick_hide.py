"""選完海克斯後浮層多快收起：用實戰截圖模擬「面板開著 → 點卡 → 面板消失」。

    .venv/Scripts/python.exe tools/test_pick_hide.py

不寫入任何使用者資料（狀態檔改到暫存資料夾、不學圖示）。
"""
import sys
import tempfile
import time
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from prism.data import DATASET  # noqa: E402
DATASET.load()
from prism import augments as A  # noqa: E402

LDP = ROOT.parent / "lol-discord-presence"
CARDS = LDP / "debug" / "screen_cards_quinn.png"
HUD = LDP / "tests" / "fixtures" / "ingame" / "hud_3picks.png"
if not HUD.exists():
    HUD = ROOT / "ui" / "_test" / "ingame_hud.jpg"
fails = 0


def check(ok, msg):
    global fails
    print(("  ok   " if ok else "  FAIL ") + msg)
    fails += 0 if ok else 1


def make():
    t = A.AugmentTracker()
    tmp = Path(tempfile.mkdtemp())
    t._state_file = tmp / "state.json"
    t._learn_later = lambda aid: None
    t.ocr = A.Ocr()
    t.ocr.warmup()
    t.reader = A.SlotReader(t.ocr, t.cat)
    t.calls = []
    t.on_change = lambda: t.calls.append(time.perf_counter())
    return t


def main():
    if not CARDS.exists():
        print("  skip 沒有海克斯面板截圖（lol-discord-presence/debug/screen_cards_quinn.png）")
        return 0
    cards = cv2.imread(str(CARDS))
    H, W = cards.shape[:2]
    hud = cv2.resize(cv2.imread(str(HUD)), (W, H))
    t = make()
    t._rect = (0, 0, W, H)
    t._grab = lambda rect: hud

    print("1. 點卡 → 浮層立刻收起")
    t._check_panel(cards)
    offers = list(t.state.offers)
    check(len([a for a in offers if a]) == 3, f"面板：{[t.cat.name(a) for a in offers if a]}")
    aid = offers[1]
    t0 = time.perf_counter()
    t.mouse.last_click = (time.time(), aid, 1)
    t.mark_pending(time.time(), aid, 1)
    snap = t.snapshot()
    dt = (time.perf_counter() - t0) * 1000
    check(snap["offers"] == [] and snap["slots"] == [], f"選項已收起（{dt:.1f} ms）")
    check(snap["picks"][-1:] == [aid], f"已選欄先放上：{t.cat.name(aid)}")
    check(len(t.calls) == 1, "有通知 hub 馬上重算")

    print("2. 面板消失 → 正式記錄（不再等 0.25 秒複查）")
    t1 = time.perf_counter()
    t._check_panel(hud)
    dt = (time.perf_counter() - t1) * 1000
    check(t.state.picks == [aid] and t._pending is None and not t._layout, f"記錄 {t.cat.name(aid)}（{dt:.0f} ms）")

    print("3. 點了卡但沒選到 → 2.5 秒後浮層放回來")
    t._check_panel(cards)
    t.mark_pending(time.time() - A.PENDING_TIMEOUT - 0.1, t.state.offers[0], 0)
    check(t.snapshot()["offers"] == [], "先收起")
    t._check_panel(cards)
    check(t._pending is None and any(t.snapshot()["offers"]), "逾時後選項回來")

    print("4. 面板開著、沒點卡、畫面一瞬間讀不到 → 不會誤判關閉")
    seq = iter([cards])
    t._grab = lambda rect: next(seq)
    t._check_panel(hud)
    check(bool(t._layout), "面板還在")
    print("全部通過" if not fails else f"{fails} 項失敗")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
