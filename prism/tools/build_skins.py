"""遊戲風格：
1. 把 ui/skins/*.css 合併成 ui/games.css（只給開發工作台 dev.html 用）
2. 產生 ui/theme_assets.json：每個風格要載入的樣式檔與「只有它用到的字型」。
   主視窗／浮層只載入目前風格的那一份，不再整包載入 16 個風格與 32 種字型。
    .venv/Scripts/python.exe tools/build_skins.py
"""
import json
import re
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "ui"
SKINS = UI / "skins"
OUT = UI / "games.css"
ASSETS = UI / "theme_assets.json"

# 字族 → Google Fonts 參數（權重）。所有風格都會用到的基本字型另外處理。
FONT_SPECS = dict(re.findall(r'family=([^&":]+)(:[^&"]*)?&display', (UI / "fonts.css").read_text(encoding="utf-8")))
FONT_SPECS = {k.replace("+", " "): v for k, v in FONT_SPECS.items()}
BASE = ["Noto Sans TC"]                       # 內文、所有風格共用
ORIGINAL = {                                   # 原創風格（樣式在 themes.css）用到的字型
    "a": ["Noto Serif TC"], "b": ["JetBrains Mono"], "c": ["Noto Serif TC", "Barlow Condensed"],
    "p1": ["JetBrains Mono"], "p2": ["JetBrains Mono"], "p3": ["JetBrains Mono"],
    "z1": ["Montserrat", "Outfit"], "z2": ["Montserrat", "Outfit"],
}


def fonts_url(families: list[str]) -> str:
    fam = [f for f in dict.fromkeys(BASE + families) if f in FONT_SPECS]
    return "https://fonts.googleapis.com/css2?" + "&".join(
        "family=" + quote(f).replace("%20", "+") + (FONT_SPECS[f] or "").replace(";", "%3B") for f in fam) + "&display=swap"


def used_fonts(css: str) -> list[str]:
    names = set()
    for decl in re.findall(r"(?:font-family|--font-[a-z]+)\s*:\s*([^;}]+)", css):
        for n in re.findall(r'"([^"]+)"', decl):
            names.add(n)
    return sorted(n for n in names if n in FONT_SPECS)


def main() -> None:
    files = sorted(SKINS.glob("*.css"))
    parts = ["/* 由 tools/build_skins.py 從 ui/skins/*.css 產生（只給 dev.html 用），請改 ui/skins/ 裡的檔案 */"]
    assets = {}
    for f in files:
        css = f.read_text(encoding="utf-8")
        parts += [f"/* ==================================================== {f.name} */", css]
        assets[f.stem] = {"css": f"skins/{f.name}", "fonts": fonts_url(used_fonts(css))}
    for tid, fam in ORIGINAL.items():
        assets[tid] = {"css": None, "fonts": fonts_url(fam)}
    OUT.write_text("\n".join(parts) + "\n", encoding="utf-8")
    ASSETS.write_text(json.dumps(assets, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {OUT.name} ({len(files)} skins) and {ASSETS.name} ({len(assets)} themes)")
    for tid, a in assets.items():
        fam = re.findall(r"family=([^:&]+)", a["fonts"])
        print(f"  {tid:<9} {', '.join(x.replace('+', ' ') for x in fam)}")


if __name__ == "__main__":
    main()
