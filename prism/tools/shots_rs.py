"""Grab Prism pages for every theme in offscreen QtWebEngine and build contact sheets.
usage: shots_rs.py <outdir> <name> <url-template with {th}> <W>x<H> <crop x0,y0,x1,y1> [themes]"""
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu --disable-logging")
from PySide6.QtCore import QUrl, QTimer, QSize
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView
from PIL import Image, ImageDraw, ImageFont

out, name, tpl, size, crop = sys.argv[1:6]
themes = (sys.argv[6].split(",") if len(sys.argv) > 6 else
          "p5r,p5x,strinova,pgr,limbus,zzz,endfield,ark,gf2,nikke,snow,ww,hsr,ba,r1999,nte,z2,z1,p1,p2,p3,b,a,c".split(","))
W, H = map(int, size.split("x"))
box = tuple(map(int, crop.split(",")))
os.makedirs(out, exist_ok=True)
app = QApplication(sys.argv)
view = QWebEngineView()
view.resize(W, H)
view.show()
shots, i = [], [0]


def nxt():
    if i[0] >= len(themes):
        sheet()
        app.quit()
        return
    view.load(QUrl(tpl.format(th=themes[i[0]])))


def loaded(ok):
    QTimer.singleShot(2600, grab)


def grab():
    # offscreen 的 grab() 有時拿到上一個畫面或還沒畫好的畫面：先丟掉一張，再等一下拿第二張
    view.update()
    view.grab()
    QTimer.singleShot(900, lambda: (view.update(), QTimer.singleShot(900, save)))


def save():
    th = themes[i[0]]
    p = os.path.join(out, f"{name}_{th}.png")
    view.grab().save(p)
    shots.append((th, p))
    i[0] += 1
    nxt()


def sheet():
    cw, chh = box[2] - box[0], box[3] - box[1]
    cols = 4 if cw < 800 else 2
    scale = min(1.0, 1800 / (cols * cw))
    tw, th_ = int(cw * scale), int(chh * scale)
    per = cols * 3
    for s in range(0, len(shots), per):
        part = shots[s:s + per]
        rows = (len(part) + cols - 1) // cols
        im = Image.new("RGB", (cols * tw, rows * (th_ + 26)), "#222")
        d = ImageDraw.Draw(im)
        try:
            f = ImageFont.truetype("msjh.ttc", 20)
        except Exception:
            f = None
        for k, (t, p) in enumerate(part):
            c = Image.open(p).convert("RGB")
            sx = c.width / W
            c = c.crop(tuple(int(v * sx) for v in box)).resize((tw, th_))
            x, y = (k % cols) * tw, (k // cols) * (th_ + 26)
            d.text((x + 6, y + 2), t, fill="#fff", font=f)
            im.paste(c, (x, y + 26))
        im.save(os.path.join(out, f"sheet_{name}_{s // per}.png"))
    print("sheets", (len(shots) + per - 1) // per)


view.loadFinished.connect(loaded)
nxt()
app.exec()
