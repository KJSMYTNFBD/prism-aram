"""從 design/ 的設計稿組出 ui/themes.css（8 個風格）。

設計稿是唯一的樣式來源：改設計稿後重跑這支即可。
    .venv/Scripts/python.exe tools/build_themes.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT.parent / "design"
OUT = ROOT / "ui" / "themes.css"


def style_of(html: str) -> str:
    return re.search(r"<style>(.*?)</style>", html, re.S).group(1)


v1 = style_of((DESIGN / "_template.html").read_text(encoding="utf-8"))
# 拿掉設計稿本身的展示框架（board chrome），從「product tokens」開始才是產品樣式
v1 = v1[v1.index("/* ============================================================ product tokens"):]
v1 = re.sub(r"@media \(max-width:900px\)\{[^}]*\}\}?", "", v1)
v1 = v1.replace(".co{display:grid;", ".co{position:relative;display:grid;")
v1 = v1.replace(".side{position:absolute;", ".side{position:absolute;isolation:isolate;")
v1 = v1.replace("@media (prefers-reduced-motion:no-preference){.card-ring.best{animation:pulse 2.4s ease-in-out infinite}}", "")

prism = (DESIGN / "_prism_variants.css").read_text(encoding="utf-8")
prism = re.sub(
    r"\.sheen\{position:relative;overflow:hidden\}\n\.sheen::after\{[^\n]*\n@media[^\n]*\n@keyframes sweep[^\n]*",
    '.sheen::after{content:"";position:absolute;inset:0;border-radius:inherit;background:linear-gradient(105deg,transparent 42%,rgba(255,255,255,.22) 50%,transparent 58%) no-repeat;background-size:300% 100%;background-position:120% 0;pointer-events:none}\n'
    "@media (prefers-reduced-motion:no-preference){.sheen::after{animation:sweep 3.6s ease-in-out infinite}}\n"
    "@keyframes sweep{0%,50%{background-position:120% 0}100%{background-position:-20% 0}}",
    prism, flags=re.S)
# v2 設計稿裡後來調整過的三條
v2 = style_of((DESIGN / "_template_v2.html").read_text(encoding="utf-8"))
for sel in (r"\[data-dir=p3\] \.card-ring\.best\{", r"\[data-dir=p2\] \.co\.best\{", r"\[data-dir=p2\] \.card-ring\.best\{"):
    final = re.search(sel + r"[^\n]*", v2).group(0)
    prism = re.sub(sel + r"[^\n]*", lambda m: final, prism)

# 效能：設計稿把 --ang 動畫掛在整頁（.prod），每一幀整頁樣式重算（主視窗每秒約 870ms 工作量、
# 遊戲浮層 190~470ms）。產品版拿掉，只讓真的要轉的小元件自己轉（見 app.css 的 .iri-spin）。
prism = prism.replace("@media (prefers-reduced-motion:no-preference){.prod{animation:spin 9s linear infinite}}\n", "")
assert "animation:spin" not in prism.split("@keyframes spin")[0], "整頁 --ang 動畫沒拿乾淨"
# 不繼承：會轉的元件只影響自己，不會牽動子孫重算
prism = prism.replace('@property --ang{syntax:"<angle>";inherits:true;', '@property --ang{syntax:"<angle>";inherits:false;')

zzz = (DESIGN / "_zzz_variants.css").read_text(encoding="utf-8")

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text("/* 由 tools/build_themes.py 從 design/ 產生，請勿手改 */\n" + v1 + "\n" + prism + "\n" + zzz, encoding="utf-8")
print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB)")
