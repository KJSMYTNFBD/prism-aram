"""Discord 大圖：把已選的海克斯拼成一張 2x2 圖，放到 Tailscale Funnel 公開的資料夾，給 Discord 用網址讀取。

- 資料夾：userdata/rp_public/（只有這個資料夾公開，裡面只放拼好的圖）
- 公開網址：設定 discordImageBase（例如 Tailscale Funnel 的 https://<機器名>.<tailnet>.ts.net:10000）
- 檔名是內容的雜湊：內容一變就是新網址（Discord 會快取舊網址的圖）；舊檔自動清掉。
"""
from __future__ import annotations

import hashlib
import io
import logging
import threading
import time
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

from .paths import USER

log = logging.getLogger("discord")

PUBLIC = USER / "rp_public"
CACHE = USER / "rp_cache"
for _d in (PUBLIC, CACHE):
    _d.mkdir(parents=True, exist_ok=True)
# 有 index.html 時 Tailscale 不會列出資料夾裡的檔名（網址根目錄只看到空白頁）
if not (PUBLIC / "index.html").exists():
    (PUBLIC / "index.html").write_text("<!doctype html><title></title>", encoding="utf-8")

SIZE = 512
RARITY = {"prismatic": (200, 162, 255), "gold": (231, 181, 74), "silver": (184, 194, 204)}
LEVELS = ["開局", "7 級", "11 級", "15 級"]
_lock = threading.Lock()
_last: dict[str, str] = {}      # key -> 檔名


def _icon(url: str | None) -> Image.Image | None:
    if not url:
        return None
    f = CACHE / (hashlib.sha1(url.encode()).hexdigest()[:20] + ".png")
    try:
        if not f.exists():
            r = requests.get(url, timeout=8)
            r.raise_for_status()
            f.write_bytes(r.content)
        return Image.open(f).convert("RGBA")
    except Exception:
        log.debug("icon fetch failed: %s", url, exc_info=True)
        return None


def _font(px: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("msjhbd.ttc", "msjh.ttc", "NotoSansTC-Bold.ttf"):
        try:
            return ImageFont.truetype(name, px)
        except OSError:
            continue
    return ImageFont.load_default()


def compose(picks: list[dict]) -> bytes:
    """2x2：依序放 4 個海克斯（稀有度色框）；還沒選的格子畫虛框＋等級。"""
    img = Image.new("RGBA", (SIZE, SIZE), (14, 15, 18, 255))
    d = ImageDraw.Draw(img)
    gap, pad = 12, 10
    cell = (SIZE - pad * 2 - gap) // 2
    font = _font(40)
    for i in range(4):
        x = pad + (i % 2) * (cell + gap)
        y = pad + (i // 2) * (cell + gap)
        p = picks[i] if i < len(picks) else None
        if p and p.get("id"):
            col = RARITY.get(p.get("rarity") or "", (120, 120, 130))
            d.rounded_rectangle([x, y, x + cell, y + cell], radius=28, fill=(26, 28, 33, 255))
            ic = _icon(p.get("icon"))
            if ic:
                inner = cell - 36
                ic = ic.resize((inner, inner), Image.LANCZOS)
                img.alpha_composite(ic, (x + 18, y + 18))
            d.rounded_rectangle([x, y, x + cell, y + cell], radius=28, outline=col + (255,), width=8)
        else:
            d.rounded_rectangle([x + 6, y + 6, x + cell - 6, y + cell - 6], radius=24,
                                outline=(70, 72, 80, 255), width=4)
            label = "？" if p else LEVELS[i]
            tw = d.textlength(label, font=font)
            d.text((x + (cell - tw) / 2, y + cell / 2 - 26), label, font=font, fill=(110, 112, 122, 255))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "PNG", optimize=True)
    return buf.getvalue()


def publish(base: str, picks: list[dict]) -> str | None:
    """拼圖、存檔，回傳公開網址；沒有海克斯或沒設定網址就回 None。"""
    if not base or not picks:
        return None
    key = "|".join(f"{p.get('id')}" for p in picks)
    with _lock:
        name = _last.get(key)
        if not name or not (PUBLIC / name).exists():
            data = compose(picks)
            name = hashlib.sha1(data).hexdigest()[:24] + ".png"
            (PUBLIC / name).write_bytes(data)
            _last.clear()
            _last[key] = name
            _cleanup(keep=name)
            log.info("Discord 拼圖已更新：%s", name)
    return base.rstrip("/") + "/" + name


def _cleanup(keep: str) -> None:
    """只留最近的圖：其他超過 10 分鐘的刪掉（Discord 可能還在讀剛換掉的那張）。"""
    now = time.time()
    for f in PUBLIC.glob("*.png"):
        if f.name != keep and now - f.stat().st_mtime > 600:
            try:
                f.unlink()
            except OSError:
                pass
