"""產生風格選單用的預覽圖：ui/previews/<id>_pick.jpg（選海克斯）與 <id>_mini.jpg（對局中，裁切到小浮窗附近）。
用跟主程式相同的 QtWebEngine 算繪，等資料與字型到齊後再截圖。需要兩個假資料伺服器：
    .venv/Scripts/python.exe app.py --mock offers --server-only   -> --pick-port（預設 47815）
    .venv/Scripts/python.exe app.py --mock ingame --server-only   -> --mini-port（預設 47816）
    .venv/Scripts/python.exe tools/make_previews.py [--only id1,id2]
"""
import argparse
import json
import sys
from pathlib import Path

from PySide6.QtCore import QRect, QTimer, Qt, QUrl
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "ui"
W, H = 1280, 800
OUT_W, OUT_H = 800, 500

# 等「浮層內容出現＋字型載入完成」，回傳要裁切的區域
PROBE = """(() => {
  const ready = document.fonts.status === 'loaded';
  const el = document.querySelector(%s);
  if (!ready || !el) return 'null';
  const r = el.getBoundingClientRect();
  return JSON.stringify([r.left, r.top, r.width, r.height]);
})()"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pick-port", type=int, default=47815)
    ap.add_argument("--mini-port", type=int, default=47816)
    ap.add_argument("--only")
    a = ap.parse_args()
    ids = [t["id"] for g in json.loads((UI / "themes.json").read_text(encoding="utf-8"))["groups"] for t in g["items"]]
    if a.only:
        ids = [i for i in ids if i in a.only.split(",")]
    (UI / "previews").mkdir(exist_ok=True)
    jobs = [(tid, mode, port) for tid in ids for mode, port in (("pick", a.pick_port), ("mini", a.mini_port))]

    app = QApplication(sys.argv)
    view = QWebEngineView()
    view.setAttribute(Qt.WA_DontShowOnScreen, True)
    view.resize(W, H)
    view.show()
    state = {"i": -1, "tries": 0}

    def next_job():
        state["i"] += 1
        state["tries"] = 0
        if state["i"] >= len(jobs):
            app.quit()
            return
        tid, mode, port = jobs[state["i"]]
        view.load(QUrl(f"http://127.0.0.1:{port}/overlay.html?theme={tid}&demo=1"))
        QTimer.singleShot(1200, probe)

    def probe():
        tid, mode, _ = jobs[state["i"]]
        sel = "'.side'" if mode == "pick" else "'.mini'"
        view.page().runJavaScript(PROBE % sel, 0, lambda r: got(json.loads(r) if isinstance(r, str) and r else None))

    def got(rect):
        tid, mode, _ = jobs[state["i"]]
        state["tries"] += 1
        if rect is None and state["tries"] < 20:
            QTimer.singleShot(300, probe)
            return
        # 再等一下讓圖示、動畫跑完
        QTimer.singleShot(900, lambda: save(rect))

    def save(rect):
        tid, mode, _ = jobs[state["i"]]
        img = view.grab().toImage()
        if mode == "mini" and rect:
            x, y, w, h = rect
            # 以小浮窗為中心，裁出 16:10 區域（小浮窗約佔一半高度）
            ch = max(h * 1.9, 240)
            cw = ch * OUT_W / OUT_H
            cx = max(0, min(W - cw, x - 24))
            cy = max(0, min(H - ch, y + h / 2 - ch / 2))
            d = img.width() / W   # 高 DPI 螢幕上 grab() 是實體像素
            img = img.copy(QRect(int(cx * d), int(cy * d), int(cw * d), int(ch * d)))
        img = img.scaled(OUT_W, OUT_H, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        out = UI / "previews" / f"{tid}_{mode}.jpg"
        img.save(str(out), "JPG", 86)
        print(("ok  " if rect else "WARN（沒等到內容）"), out.name, flush=True)
        next_job()

    QTimer.singleShot(0, next_job)
    app.exec()


if __name__ == "__main__":
    main()
