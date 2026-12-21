"""組隊房間畫面：找出每個人站在哪一面旗幟（客戶端畫面上 5 面，自己在中間）。

LCU 不會告訴我們誰站在哪一格，所以直接讀畫面：只截旗幟上「名字」那一條橫帶，
OCR 讀出來再跟房間成員的名字比對。好處：
- 用名字對人，不靠順序猜 —— 不會把戰績放到別人的旗幟上
- 客戶端切到商店、收藏等其他頁面時讀不到名字，浮層自然就不顯示
只讀畫面，不操作客戶端。
"""
from __future__ import annotations

import ctypes
import logging
import threading
import time
from ctypes import wintypes

log = logging.getLogger("lobby")
user32 = ctypes.windll.user32

# 實測客戶端 1920x1080（其他大小等比例）：旗幟中心 x、間距、名字那一條的高度範圍
CENTER_X, PITCH = 788, 294.5
NAME_BAND = (522, 612)
BAND_X = (40, 1536)


def client_rect() -> tuple[int, int, int, int] | None:
    """客戶端（RCLIENT）在前景時的客戶區，實際像素。"""
    hwnd = user32.FindWindowW("RCLIENT", None)
    if not hwnd or user32.IsIconic(hwnd) or not user32.IsWindowVisible(hwnd) or user32.GetForegroundWindow() != hwnd:
        return None
    rc = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rc))
    pt = wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    if rc.right < 400 or rc.bottom < 300:
        return None
    return pt.x, pt.y, rc.right, rc.bottom


def _norm(s: str) -> str:
    return "".join(ch for ch in (s or "").casefold() if ch.isalnum())


def match_slots(texts: list[tuple[str, float]], width: int, names: dict[str, str]) -> dict[str, int]:
    """texts：[(OCR 文字, 中心 x（客戶端像素）)]；names：{puuid: 名字}。回傳 {puuid: 第幾面旗幟（0~4）}。"""
    from rapidfuzz import fuzz
    u = width / 1920
    best: dict[str, tuple[float, int]] = {}
    for txt, cx in texts:
        t = _norm(txt)
        if len(t) < 2:
            continue
        slot = round((cx / u - CENTER_X) / PITCH) + 2
        if not 0 <= slot <= 4:
            continue
        for pu, nm in names.items():
            n = _norm(nm)
            if not n:
                continue
            sc = fuzz.ratio(t, n)
            if len(n) >= 4 and (t in n or n in t) and min(len(t), len(n)) >= 0.6 * max(len(t), len(n)):
                sc = max(sc, 90)
            need = 85 if len(n) <= 3 else 72
            if sc >= need and sc > best.get(pu, (0, 0))[0]:
                best[pu] = (sc, slot)
    # 同一格只留分數最高的人
    out: dict[str, int] = {}
    for pu, (sc, slot) in sorted(best.items(), key=lambda kv: -kv[1][0]):
        if slot not in out.values():
            out[pu] = slot
    return out


class LobbySlots:
    """背景執行緒：房間畫面在前景時每秒讀一次名字。"""

    def __init__(self, get_ocr, grabber=None) -> None:
        self.get_ocr = get_ocr              # () -> Ocr | None（OCR 引擎由海克斯辨識那邊載入、共用）
        self.names: dict[str, str] = {}     # 現在房間裡的人 {puuid: 名字}；空的就不讀
        self.slots: dict[str, int] = {}
        self.on_change = None
        self._ref = None                    # 上次 OCR 時那一條的縮圖：畫面沒變就不用再 OCR（一次約 0.4 秒）
        self._rect = None                   # 上一輪客戶端的位置：還在動（拖曳視窗中）就先不讀
        self._empty = 0
        self._grab = grabber
        threading.Thread(target=self._loop, daemon=True, name="lobby-slots").start()

    def set_members(self, names: dict[str, str]) -> None:
        self.names = dict(names)
        if not names and self.slots:
            self._set({})

    def _set(self, slots: dict[str, int]) -> None:
        if slots != self.slots:
            self.slots = slots
            if self.on_change:
                self.on_change()

    def _loop(self) -> None:
        while True:
            time.sleep(0.3)
            try:
                self._tick()
            except Exception:
                log.exception("房間名字辨識失敗")
                time.sleep(5)

    def _tick(self) -> None:
        names, ocr = self.names, self.get_ocr()
        rect = client_rect() if names else None
        if not names:
            self._set({})
            self._ref = None
            return
        # 客戶端不在前景（切去別的視窗）：浮層那邊自己會藏；誰站哪面旗幟先記著，切回來馬上顯示
        if ocr is None or rect is None:
            return
        moving, self._rect = rect != self._rect, rect
        if moving:
            return                          # 視窗正在拖曳／縮放：等停下來再讀，對到的位置先留著
        if self._grab is None:
            from .augments import Grabber
            self._grab = Grabber()
        x, y, w, h = rect
        u = h / 1080
        bx0, bx1 = int(BAND_X[0] * u), int(BAND_X[1] * u)
        by0, by1 = int(NAME_BAND[0] * u), int(NAME_BAND[1] * u)
        img = self._grab.grab((x + bx0, y + by0, bx1 - bx0, by1 - by0))
        small = img[::4, ::4].mean(axis=2)
        if self._ref is not None and self._ref[0].shape == small.shape and set(self._ref[1]) == set(names) \
                and float(abs(small - self._ref[0]).mean()) < 6:
            return                          # 名字那一條跟上次一樣：結果不變
        self._ref = (small, dict(names))
        texts = [(t, cx + bx0) for t, cx, _ in ocr.detect(img)]
        found = match_slots(texts, w, names)
        if found:
            self._empty = 0
            # 名字有時讀不到（滑鼠移過去的提示框等）：已經對到的先留著
            used = set(found.values())
            merged = {**{k: v for k, v in self.slots.items() if k in names and v not in used}, **found}
            self._set(merged)
        else:
            # 一個名字都讀不到：不在房間畫面（商店、收藏…）。連續兩次才收（偶爾動畫或提示框擋住）
            self._empty += 1
            if self._empty == 1:
                self._ref = None            # 下一輪再讀一次確認
            else:
                self._set({})               # 之後畫面沒變就不再讀（不會在商店頁一直跑 OCR）
