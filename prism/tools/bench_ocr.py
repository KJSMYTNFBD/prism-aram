"""海克斯辨識效能測試：量測各步驟耗時與 CPU 時間（用存下來的遊戲截圖，不需要開遊戲）。
    .venv/Scripts/python.exe tools/bench_ocr.py
"""
import sys
import time
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prism import augments as A  # noqa: E402
from prism.data import DATASET  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PANEL = ROOT / "lol-discord-presence" / "debug" / "screen_cards_quinn.png"
NOPANEL = ROOT / "lol-discord-presence" / "tests" / "fixtures"


def timed(label, fn, n=5):
    w0, c0 = time.perf_counter(), time.process_time()
    for _ in range(n):
        r = fn()
    w, c = (time.perf_counter() - w0) / n * 1000, (time.process_time() - c0) / n * 1000
    print(f"  {label:<34} 牆鐘 {w:7.1f} ms   CPU {c:7.1f} ms")
    return r


def main():
    DATASET.load()
    cat = A.Catalogue()
    t = time.perf_counter()
    ocr = A.Ocr()
    print(f"OCR 載入：{(time.perf_counter() - t) * 1000:.0f} ms")
    panel = cv2.imread(str(PANEL))
    print("面板截圖", panel.shape)
    hud = next((cv2.imread(str(p)) for p in sorted(NOPANEL.rglob("*hud*.png")) + sorted(NOPANEL.rglob("*.png"))
                if "card" not in p.name.lower()), None)
    timed("第一次辨識（暖機）", lambda: A.read_slots(panel, A.template_layout(panel.shape[1], panel.shape[0], "3"), ocr, cat), n=1)
    lay = timed("find_panel（有面板）", lambda: A.find_panel(panel, ocr, cat))
    print("   →", [cat.name(s.aid) if s.aid else None for s in lay])
    timed("read_slots（面板開著每次）", lambda: A.read_slots(panel, lay, ocr, cat))
    if hud is not None:
        hud = cv2.resize(hud, (panel.shape[1], panel.shape[0]))
        timed("find_panel（沒有面板）", lambda: A.find_panel(hud, ocr, cat))
    timed("detect_panel（完整偵測）", lambda: A.detect_panel(panel, ocr, cat), n=2)
    tr = A.AugmentTracker.__new__(A.AugmentTracker)
    timed("全畫面截圖 mss（每次新建）", lambda: A.AugmentTracker._grab(tr, (0, 0, 2560, 1600)))
    if hasattr(A, "Grabber"):
        g = A.Grabber()
        timed("全畫面截圖 mss（重用）", lambda: g.grab((0, 0, 2560, 1600)))
    if hasattr(A, "SlotReader"):
        sr = A.SlotReader(ocr, cat)
        sr.read(panel, lay)
        timed("SlotReader（畫面沒變，走快取）", lambda: sr.read(panel, lay))


if __name__ == "__main__":
    main()
