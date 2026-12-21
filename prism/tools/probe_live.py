"""量測：選海克斯面板開著時，稜鏡每一輪的成本（截圖、快速檢查、OCR 次數）。
面板打開時執行：.venv/Scripts/python.exe tools/probe_live.py [秒數]"""
import ctypes
import sys
import time
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np  # noqa: E402

from prism import augments as A  # noqa: E402


def game_rect():
    u = ctypes.windll.user32
    u.FindWindowW.restype = wintypes.HWND
    h = u.FindWindowW(None, "League of Legends (TM) Client")
    rc = wintypes.RECT(); u.GetClientRect(h, ctypes.byref(rc))
    pt = wintypes.POINT(0, 0); u.ClientToScreen(h, ctypes.byref(pt))
    return pt.x, pt.y, rc.right, rc.bottom


def main():
    secs = float(sys.argv[1]) if len(sys.argv) > 1 else 10
    cat = A.Catalogue()
    ocr = A.Ocr(); ocr.warmup()
    n = {"ocr": 0}
    real = ocr.read
    def counted(img):
        n["ocr"] += 1
        return real(img)
    ocr.read = counted
    reader = A.SlotReader(ocr, cat)
    g = A.Grabber()
    rect = game_rect()
    W, H = rect[2], rect[3]
    full = g.grab(rect)
    layout = A.find_panel(full, ocr, cat) if hasattr(A, "find_panel") else []
    print("rect", rect, "layout", len(layout), "ocr calls for layout", n["ocr"]); n["ocr"] = 0
    diffs, t_grab, t_read, rounds = [], 0.0, 0.0, 0
    prev = {}
    t_end = time.time() + secs
    while time.time() < t_end:
        t = time.perf_counter(); fr = g.grab(rect); t_grab += time.perf_counter() - t
        t = time.perf_counter(); ids = reader.read(fr, layout); t_read += time.perf_counter() - t
        for i, sl in enumerate(layout):
            import cv2
            th = cv2.resize(cv2.cvtColor(A.title_crop(fr, sl), cv2.COLOR_BGR2GRAY), (96, 12), interpolation=cv2.INTER_AREA).astype(np.int16)
            if i in prev:
                diffs.append(float(np.abs(prev[i] - th).mean()))
            prev[i] = th
        rounds += 1
        time.sleep(0.3)
    print(f"rounds {rounds}  ocr calls {n['ocr']}  grab {t_grab/rounds*1000:.1f} ms  read {t_read/rounds*1000:.1f} ms")
    print("ids", [cat.name(i) if i else None for i in ids])
    if diffs:
        d = np.array(diffs); print(f"title thumb diff: mean {d.mean():.2f}  p90 {np.percentile(d,90):.2f}  max {d.max():.2f}  (cache threshold 4.0)")


if __name__ == "__main__":
    main()
