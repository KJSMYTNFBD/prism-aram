"""使用者設定（userdata/settings.json）。"""
from __future__ import annotations

import json
import threading
from pathlib import Path

from .paths import SETTINGS

# 風格清單的唯一來源是 ui/themes.json（主視窗的選單也讀它）
from .paths import UI as _UI
_THEMES_JSON = json.loads((_UI / "themes.json").read_text(encoding="utf-8"))
THEMES = {t["id"]: t["name"] for g in _THEMES_JSON["groups"] for t in g["items"]}

DEFAULTS = {
    "theme": "z2",
    "overlayCards": True,      # 海克斯卡片上方的結論
    "overlaySide": True,       # 右側排名
    "overlayMini": True,       # 平常對局的小浮窗
    "roster": True,            # 房間／選角／載入畫面顯示每個人的近期戰績
    "motion": True,            # 動態效果（關掉＝所有動畫停止，最省資源）
    "discord": True,
    "discordClientId": "1583064751796387904",
    # Discord 大圖用 4 個海克斯拼成的圖（放在 Tailscale Funnel 公開的資料夾）；空字串＝不用拼圖
    "discordImageBase": "",
}


class Settings:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.data = dict(DEFAULTS)
        if SETTINGS.exists():
            try:
                self.data.update(json.loads(SETTINGS.read_text(encoding="utf-8")))
            except Exception:
                pass
        if self.data.get("theme") not in THEMES:
            self.data["theme"] = DEFAULTS["theme"]

    def get(self, k):
        return self.data.get(k, DEFAULTS.get(k))

    def update(self, patch: dict) -> dict:
        with self._lock:
            for k, v in patch.items():
                if k not in DEFAULTS:
                    continue
                if k == "theme" and v not in THEMES:
                    continue
                if isinstance(DEFAULTS[k], bool):
                    v = bool(v)
                self.data[k] = v
            SETTINGS.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
            return dict(self.data)


SETTINGS_STORE = Settings()
