"""Discord 個人狀態（Rich Presence）。"""
from __future__ import annotations

import logging
import threading
import time

log = logging.getLogger("discord")


def build_activity(view: dict) -> dict | None:
    g = view.get("game")
    if not g:
        return None
    champ = g.get("champion") or {}
    k, d, a = g.get("kda", [0, 0, 0])
    picks = (view.get("augments") or {}).get("picks") or []
    names = [p["name"] for p in picks]
    stats = f"Lv {g.get('level', 0)} · {k}/{d}/{a}"
    # Discord 卡片只有 details / state 兩行直接看得到，而且一行大約只放得下 14 個中文字，
    # 圖片說明要滑過去才看得到。所以海克斯優先：3 個以上就把海克斯拆到兩行，戰績移到大圖說明。
    if len(names) >= 3:
        half = (len(names) + 1) // 2
        details = f"{champ.get('name', '?')}｜" + "・".join(names[:half])
        state = "・".join(names[half:])
    elif names:
        details = f"{champ.get('name', '?')} · {stats}"
        state = "海克斯 " + "・".join(names)
    else:
        details = f"{champ.get('name', '?')} · {stats}"
        state = f"💰 {int(g.get('gold', 0))} 金 · 還沒選海克斯"
    act = {
        "details": details[:128],
        "state": state[:128],
        "start": int(time.time() - g.get("time", 0)),
        "large_text": (f"{champ.get('name', '')} {stats} · 💰 {int(g.get('gold', 0))} 金 · 裝備："
                       + ("、".join(i["name"] for i in g.get("items", []) if i.get("name")) or "（尚無）"))[:128],
    }
    if champ.get("alias"):
        act["large_image"] = f"https://ddragon.leagueoflegends.com/cdn/{view.get('ddragon', '15.24.1')}/img/champion/{champ['alias']}.png"
    if picks:
        last = picks[-1]
        act["small_text"] = ("海克斯：" + "、".join(names))[:128]
        if last.get("icon"):
            act["small_image"] = last["icon"]
    return act


def with_collage(act: dict, view: dict, base: str) -> dict:
    """有設定公開網址時：大圖換成海克斯拼圖，英雄頭像改到右下小圖。"""
    picks = (view.get("augments") or {}).get("picks") or []
    if not base or not picks:
        return act
    from .rp_image import publish
    try:
        url = publish(base, picks)
    except Exception:
        log.exception("拼圖失敗")
        return act
    if not url:
        return act
    g = view.get("game") or {}
    champ = g.get("champion") or {}
    k, d, a = g.get("kda", [0, 0, 0])
    out = dict(act)
    out["small_image"] = act.get("large_image")
    out["small_text"] = f"{champ.get('name', '')} Lv {g.get('level', 0)} · {k}/{d}/{a}"[:128]
    out["large_image"] = url
    out["large_text"] = act.get("small_text") or act.get("large_text")
    return out


class DiscordPresence(threading.Thread):
    def __init__(self, client_id: str, get_view, enabled, image_base=lambda: "") -> None:
        super().__init__(daemon=True, name="discord")
        self.client_id = client_id
        self.get_view = get_view
        self.enabled = enabled
        self.image_base = image_base
        self.connected = False
        self.last: dict | None = None
        self.test_until = 0.0
        self.test_view: dict | None = None
        self.wake = threading.Event()

    def test(self, view: dict, seconds: int = 60) -> None:
        """送一段假的對局狀態到 Discord，讓使用者確認顯示效果。"""
        self.test_view = view
        self.test_until = time.time() + seconds
        log.info("Discord 測試狀態 %d 秒", seconds)
        self.wake.set()

    def run(self) -> None:
        from pypresence import Presence
        from pypresence.exceptions import DiscordNotFound, InvalidID, PipeClosed
        rpc = None
        shown = False
        while True:
            try:
                testing = time.time() < self.test_until
                if not self.enabled() and not testing:
                    if rpc and shown:
                        rpc.clear()
                        shown = False
                    time.sleep(5)
                    continue
                if rpc is None:
                    rpc = Presence(self.client_id)
                    rpc.connect()
                    self.connected = True
                    log.info("已連上 Discord")
                view = self.test_view if testing else self.get_view()
                act = build_activity(view)
                if act:
                    act = with_collage(act, view, self.image_base())
                    rpc.update(**act)
                    self.last, shown = act, True
                elif shown:
                    rpc.clear()
                    self.last, shown = None, False
            except (DiscordNotFound, PipeClosed, ConnectionError, FileNotFoundError):
                rpc, shown, self.connected = None, False, False
                time.sleep(30)
                continue
            except InvalidID:
                log.error("Discord Application ID 無效")
                time.sleep(300)
            except Exception:
                log.exception("Discord 更新失敗")
                rpc, shown, self.connected = None, False, False
            self.wake.wait(15)
            self.wake.clear()
