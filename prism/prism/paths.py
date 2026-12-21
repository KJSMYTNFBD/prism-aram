"""所有檔案位置集中在這裡。程式碼在 prism/，使用者資料在 userdata/（不進版控）。"""
from pathlib import Path

import os
import sys

# 打包成 exe（PyInstaller）時：介面檔案在解壓出來的資料夾，使用者資料放 %LOCALAPPDATA%\Prism（安裝資料夾不一定能寫）
FROZEN = bool(getattr(sys, "frozen", False))
ROOT = Path(getattr(sys, "_MEIPASS", "")) if FROZEN else Path(__file__).resolve().parents[1]
UI = ROOT / "ui"
USER = (Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Prism") if FROZEN else ROOT / "userdata"
DATA = USER / "data"              # 公開遊戲資料（Data Dragon／CommunityDragon／arammayhem，依版本存放）
ICONS = USER / "icons"            # 海克斯官方圖示（圖示比對用）
LEARNED = USER / "learned_icons"  # 從遊戲 HUD 學到的真實圖示
DEBUG = USER / "debug"
LOG = USER / "prism.log"
SETTINGS = USER / "settings.json"
AUG_STATE = USER / "augments_state.json"
AUG_LAYOUT = USER / "augments_layout.json"
OCR_ALIASES = USER / "ocr_aliases.json"   # OCR 讀錯的字 → 正確海克斯（自動／手動學到的）
REVIEW = USER / "review"             # 讀不出來的卡片標題截圖（之後手動標註用）

for d in (USER, DATA, ICONS, LEARNED, DEBUG, REVIEW):
    d.mkdir(parents=True, exist_ok=True)
