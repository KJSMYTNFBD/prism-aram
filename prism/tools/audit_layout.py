"""跑版檢查：用跟稜鏡一樣的 QtWebEngine，逐一開每種風格 × 每個畫面，找出超出容器的元素。

先開假資料伺服器（各一個）：
    .venv/Scripts/python.exe app.py --mock offline|champselect|ingame|offers --server-only
再執行：
    .venv/Scripts/python.exe tools/audit_layout.py --main 47816:lobby,47817:cs,47818:ingame --overlay 47819 --widths 380,460,620
結果印出來，有問題的畫面另存截圖到 --shots 資料夾。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[1]
THEMES = [i["id"] for g in json.loads((ROOT / "ui" / "themes.json").read_text(encoding="utf-8"))["groups"] for i in g["items"]]

MAIN_JS = r"""(() => {
  const main = document.querySelector('.main'); if (!main) return {err: 'no .main'};
  const cr = main.getBoundingClientRect(), right = cr.left + main.clientWidth;
  const bad = [];
  main.querySelectorAll('*').forEach(el => {
    const cs = getComputedStyle(el); if (cs.position === 'absolute' || cs.position === 'fixed') return;
    const r = el.getBoundingClientRect();
    if (r.width && r.right > right + 1) bad.push(`${el.tagName.toLowerCase()}.${(el.className && el.className.baseVal === undefined ? el.className : '').split(' ').join('.')} +${Math.round(r.right - right)}`);
  });
  return {sw: main.scrollWidth - main.clientWidth, bad: [...new Set(bad)].slice(0, 6)};
})()"""

# 浮層：每個 .ov 方塊裡，文字被截掉（scrollWidth > clientWidth）或子元素超出方塊、方塊彼此重疊、超出畫面
OV_JS = r"""(() => {
  const bad = [], boxes = [...document.querySelectorAll('.ov')];
  for (const ov of boxes) {
    const b = ov.getBoundingClientRect();
    if (b.right > innerWidth + 1 || b.bottom > innerHeight + 1 || b.left < -1 || b.top < -1) bad.push(`${ov.className} 超出畫面`);
    ov.querySelectorAll('*').forEach(el => {
      const r = el.getBoundingClientRect(); if (!r.width) return;
      const cs = getComputedStyle(el);
      if (r.right > b.right + 1.5 || r.left < b.left - 1.5) bad.push(`${ov.className.split(' ')[1]}>${el.tagName.toLowerCase()}.${String(el.className).split(' ')[0]} 橫向超出 ${Math.round(Math.max(r.right - b.right, b.left - r.left))}px`);
      if (el.children.length === 0 && el.scrollWidth > el.clientWidth + 1 && cs.overflow !== 'visible') bad.push(`${el.tagName.toLowerCase()}.${String(el.className).split(' ')[0]} 文字被截`);
    });
  }
  const cos = [...document.querySelectorAll('.card-ov')].map(e => e.getBoundingClientRect());
  for (let i = 0; i < cos.length; i++) for (let j = i + 1; j < cos.length; j++)
    if (cos[i].right > cos[j].left + 1 && cos[j].right > cos[i].left + 1 && cos[i].bottom > cos[j].top && cos[j].bottom > cos[i].top) bad.push(`卡片 ${i + 1}、${j + 1} 重疊`);
  const list = document.querySelector('.side .list');
  if (list) { const lb = list.getBoundingClientRect(); [...list.children].forEach(li => { const r = li.getBoundingClientRect(); if (r.top < lb.bottom - 1 && r.bottom > lb.bottom + 1) bad.push('右側清單最後一列被切一半'); }); }
  const side = document.querySelector('.side'); if (side) { const s = side.getBoundingClientRect();
    cos.forEach((c, i) => { if (c.right > s.left + 1 && s.right > c.left + 1 && c.bottom > s.top && s.bottom > c.top) bad.push(`卡片 ${i + 1} 被右側清單蓋住`); }); }
  return {n: boxes.length, bad: [...new Set(bad)].slice(0, 8)};
})()"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--main", default="")
    ap.add_argument("--overlay", default="")
    ap.add_argument("--widths", default="380,460,620")
    ap.add_argument("--sizes", default="1280x800,1920x1080,2560x1600")
    ap.add_argument("--themes", default=",".join(THEMES))
    ap.add_argument("--shots", default="")
    ap.add_argument("--all", action="store_true", help="每個畫面都印結果、都存截圖（確認檢查真的有跑）")
    a = ap.parse_args()
    jobs = []
    for spec in filter(None, a.main.split(",")):
        port, name = spec.split(":")
        for w in map(int, a.widths.split(",")):
            for th in a.themes.split(","):
                pg = {"codex": "&page=codex", "codexd": "&page=codex", "guide": "&page=guide", "menu": "", "me": "&page=me", "meg": "&page=me"}.get(name, "")
                jobs.append(("main", name, th, w, 900, f"http://127.0.0.1:{port}/main.html?theme={th}{pg}"))
    if a.overlay:
        for size in a.sizes.split(","):
            w, h = map(int, size.split("x"))
            for th in a.themes.split(","):
                jobs.append(("overlay", "pick", th, w, h, f"http://127.0.0.1:{a.overlay}/overlay.html?theme={th}&demo=1"))

    app = QApplication(sys.argv)
    view = QWebEngineView()
    view.setPage(QWebEnginePage(QWebEngineProfile(view), view))
    view.show()
    shots = Path(a.shots) if a.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    results, idx = {}, [0]

    def step():
        if idx[0] >= len(jobs):
            print(json.dumps(results, ensure_ascii=False, indent=1))
            print(f"檢查 {len(jobs)} 個畫面，有問題 {len(results)} 個")
            app.quit()
            return
        kind, name, th, w, h, url = jobs[idx[0]]
        view.resize(w, h)
        view.load(QUrl(url))

    def loaded(_ok):
        kind, name, th, w, h, url = jobs[idx[0]]
        pre = {"lobby": "document.querySelector('[data-mh]') && document.querySelector('[data-mh]').click();",
               "codexd": "setTimeout(() => document.querySelector('[data-cx]').click(), 600);",
               "guide": "setTimeout(() => document.querySelector('[data-cid]').click(), 600);",
               "menu": "document.querySelector('#themeBtn').click();"}.get(name, "")
        QTimer.singleShot(1400, lambda: view.page().runJavaScript(pre, 0, lambda _: QTimer.singleShot(1500 if name in ("codexd", "guide") else 400, check)))

    def check():
        kind, name, th, w, h, url = jobs[idx[0]]
        # 物件回傳在 PySide6 會變成空字串：一律在頁面裡 JSON.stringify 再解析
        view.page().runJavaScript(f"(() => {{ try {{ return JSON.stringify({MAIN_JS if kind == 'main' else OV_JS}); }} catch (e) {{ return JSON.stringify({{err: String(e)}}); }} }})()", 0,
                                  lambda s: got(json.loads(s) if s else {"err": "沒有回傳"}))

    def got(r):
        kind, name, th, w, h, url = jobs[idx[0]]
        key = f"{kind}/{name}/{th}/{w}x{h}"
        keep = a.all or not r or r.get("err") or r.get("sw", 0) > 0 or r.get("bad")
        if keep:
            results[key] = r

        def advance():
            idx[0] += 1
            step()
        if keep and shots:
            # offscreen 模式下 grab() 拿到的可能是上一個畫面：先等它重畫一次再截
            view.update()
            QTimer.singleShot(900, lambda: (view.grab().save(str(shots / (key.replace("/", "_") + ".png"))), advance()))
        else:
            QTimer.singleShot(0, advance)

    view.loadFinished.connect(loaded)
    step()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
