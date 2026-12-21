"""海克斯（Augment）辨識 — 截圖 OCR + 推斷選了哪一張.

設計（參考 aramhex / mayhem-overlay 等開源專案的做法）：
1. 官方 2999 API 判斷：是否在海克斯大亂鬥、等級（推算該有幾個海克斯）、是否陣亡。
   只有「還有海克斯沒選」且「可能正在選」（陣亡 / 剛復活 / 開局）時才截圖，平常不耗 CPU。
2. 只截遊戲視窗中間的卡片標題那一條，RapidOCR 讀字，再用模糊比對對到海克斯名稱表
   （繁中 + 簡中名稱表都比對，最後一律顯示繁中名）。
3. 先用已知版面（三張／四張）只辨識各卡標題（約 0.1 秒）；對不到時才偶爾做一次完整偵測（慢），
   學到的新版面存進 augments_layout.json。看到面板後持續追蹤重骰。
4. 選了哪個：獨立執行緒每 20ms 輪詢 GetAsyncKeyState / GetCursorPos（唯讀，不掛 hook、不送輸入），
   面板開著時點在某張卡上、接著面板關閉或換下一輪 = 選了那張（點重骰、隱藏按鈕不算）。
   點到「名稱沒讀到」的卡時，看英雄頭像左邊海克斯欄新出現的格子，用圖示比對補上。
   注意：那一區會在「屬性」與「海克斯」分頁間切換，所以 HUD 只當輔助，不當觸發條件。

完全不讀遊戲記憶體、不注入、不模擬輸入。
"""
from __future__ import annotations

import ctypes
import json
import logging
import re
import threading
import time
from ctypes import wintypes
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .paths import AUG_LAYOUT, AUG_STATE, DEBUG, ICONS, LEARNED, OCR_ALIASES, REVIEW

log = logging.getLogger("augments")

PICK_LEVELS = (7, 11, 15)        # 開局 1 個 + 7/11/15 級各 1 個
MAX_AUGMENTS = 5                 # 少數特殊海克斯可以拿第 5 個
PENDING_TIMEOUT = 2.5     # 點了卡之後，面板超過這麼久還在（選項沒變）就當作沒選

# 版面（相對於遊戲畫面高度 H；由 1920x1080 實際截圖量測）
BAND_Y = (0.33, 0.47)            # 卡片標題所在的橫條
BAND_X = (0.06, 0.94)
CARD_HALF_W = 0.15               # 卡片寬約 0.30H
CARD_TOP = -0.23                 # 卡片上緣 = 標題 y - 0.23H
CARD_BOTTOM = 0.26               # 卡片下緣；重骰按鈕約在 +0.30H，不算
TITLE_HALF_H = 0.016
TITLE_HALF_W = 0.13


# ---------------------------------------------------------------- catalogue
def _norm(s: str) -> str:
    s = s.replace("：", ":").replace("！", "!").replace("　", "")
    return re.sub(r"[\s·・\-_.,，。'\"“”]", "", s)


class Catalogue:
    def __init__(self, files: list[Path] | None = None) -> None:
        """files：海克斯名稱檔（第一個是顯示語言＝繁中，其餘只用來比對 OCR）。"""
        if files is None:
            from .data import DATASET
            files = DATASET.augment_name_files()
        self.by_id: dict[int, dict] = {}
        self.names: list[tuple[str, int]] = []   # (normalized name, id)
        for path in files:
            if not path.exists():
                continue
            for a in json.loads(path.read_text(encoding="utf-8"))["data"]:
                aid = int(a["id"])
                self.by_id.setdefault(aid, a)        # 繁中先載入，所以顯示名一律是繁中
                self.names.append((_norm(a["name"]), aid))
        self._choices = [n for n, _ in self.names]
        self.alias_file = OCR_ALIASES
        self.aliases: dict[str, int] = {}
        try:
            self.aliases = {k: int(v) for k, v in json.loads(self.alias_file.read_text(encoding="utf-8")).items()}
        except Exception:
            pass

    def add_alias(self, text: str, aid: int) -> None:
        """OCR 讀成 text 的其實是 aid：記下來，下次直接對到（讀對的字不用記）。"""
        t = _norm(text)
        if len(t) < 2 or not aid or self.match_strict(text) == aid or self.aliases.get(t) == aid:
            return
        self.aliases[t] = aid
        try:
            self.alias_file.write_text(json.dumps(self.aliases, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception:
            log.debug("save aliases failed", exc_info=True)
        log.info("學到 OCR 對照：「%s」→ %s", text, self.name(aid))

    def rarity(self, aid: int | None) -> str | None:
        return self.by_id.get(aid, {}).get("rarity") if aid else None

    def name(self, aid: int) -> str:
        return self.by_id.get(aid, {}).get("name", f"#{aid}")

    def icon(self, aid: int) -> str | None:
        return self.by_id.get(aid, {}).get("iconUrl")

    def match(self, text: str, pool: set[int] | None = None) -> int | None:
        """OCR 文字 → 海克斯 ID。先查學到的對照表，再嚴格比對；
        有 pool（同一輪其他卡的稀有度、本局還沒出現過的）時，再放寬門檻在 pool 裡找。"""
        t = _norm(text)
        if len(t) < 2:
            return None
        if t in self.aliases:
            return self.aliases[t]
        aid = self.match_strict(text)
        if aid is not None or not pool:
            return aid
        from rapidfuzz import fuzz, process
        cand = [(n, a) for n, a in self.names if a in pool]
        hits = process.extract(t, [n for n, _ in cand], scorer=fuzz.ratio, limit=6)
        best: dict[int, float] = {}
        for _, score, idx in hits:
            a = cand[idx][1]
            best[a] = max(best.get(a, 0), score)
        ranked = sorted(best.items(), key=lambda x: -x[1])
        if ranked and ranked[0][1] >= 55 and (len(ranked) == 1 or ranked[0][1] - ranked[1][1] >= 10):
            log.info("寬鬆比對：「%s」→ %s（%.0f 分）", text, self.name(ranked[0][0]), ranked[0][1])
            return ranked[0][0]
        return None

    def match_strict(self, text: str) -> int | None:
        from rapidfuzz import fuzz, process
        t = _norm(text)
        if len(t) < 2:
            return None
        hit = process.extractOne(t, self._choices, scorer=fuzz.ratio)
        if not hit:
            return None
        name, score, idx = hit
        need = 100 if len(name) <= 2 else (80 if len(name) <= 4 else 72)
        if score >= need and abs(len(name) - len(t)) <= max(1, len(name) // 3):
            return self.names[idx][1]
        return None


# ---------------------------------------------------------------- OCR
def _no_spin_sessions() -> None:
    """onnxruntime 的執行緒預設做完運算後會空轉等下一個工作（吃滿 CPU 核心），關掉，把 CPU 讓給遊戲。"""
    from rapidocr.inference_engine.onnxruntime import main as ort_main
    cls = ort_main.OrtInferSession
    if getattr(cls, "_prism_nospin", False):
        return
    orig = cls._init_sess_opts

    def opts(cfg):
        o = orig(cfg)
        o.add_session_config_entry("session.intra_op.allow_spinning", "0")
        o.add_session_config_entry("session.inter_op.allow_spinning", "0")
        return o
    cls._init_sess_opts = staticmethod(opts)
    cls._prism_nospin = True


class Ocr:
    def __init__(self) -> None:
        from rapidocr import RapidOCR
        _no_spin_sessions()
        self.eng = RapidOCR(params={
            "Global.use_cls": False,
            "EngineConfig.onnxruntime.intra_op_num_threads": 2,   # 別跟遊戲搶 CPU
            "EngineConfig.onnxruntime.inter_op_num_threads": 1,
            # 偵測模型預設把「短邊」放大到 736：對又扁又長的標題橫條會放大成上萬像素寬（一次 20 秒）。
            "Det.limit_type": "max",
            "Det.limit_side_len": 960,
        })
        self.lock = threading.Lock()
        self.calls = 0

    def warmup(self) -> None:
        """先跑一次辨識，把模型載入與第一次推論的成本（約 4 秒）放在開程式時，而不是第一次選海克斯時。"""
        img = np.zeros((32, 160, 3), np.uint8)
        import cv2
        cv2.putText(img, "Prism", (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        self.read(img)

    def detect(self, img: np.ndarray):
        """整條偵測：回傳 [(text, cx, cy)]，座標為 img 像素。"""
        with self.lock:
            r = self.eng(img, use_det=True, use_cls=False, use_rec=True)
        out = []
        for box, txt in zip(r.boxes if r.boxes is not None else [], r.txts or []):
            out.append((txt, float(box[:, 0].mean()), float(box[:, 1].mean())))
        return out

    def read(self, img: np.ndarray) -> str:
        with self.lock:
            self.calls += 1
            r = self.eng(img, use_det=False, use_cls=False)
        return (r.txts or [""])[0]


@dataclass
class Slot:
    cx: float          # 視窗內像素
    cy: float
    aid: int | None


def _scale(img: np.ndarray, H: int) -> tuple[np.ndarray, float]:
    import cv2
    s = 720 / H
    if s < 1:
        return cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), s
    return img, 1.0


def detect_panel(frame: np.ndarray, ocr: Ocr, cat: Catalogue) -> list[Slot]:
    """完整偵測：找出畫面上所有海克斯卡的標題位置與 ID（由左到右）。"""
    H, W = frame.shape[:2]
    x0, y0 = int(BAND_X[0] * W), int(BAND_Y[0] * H)
    band = frame[y0:int(BAND_Y[1] * H), x0:int(BAND_X[1] * W)]
    band, s = _scale(band, H)
    slots = []
    for txt, bx, by in ocr.detect(band):
        aid = cat.match(txt)
        if aid is not None:
            slots.append(Slot(x0 + bx / s, y0 + by / s, aid))
    # 同一行（標題 y 相近）才算一組卡；以出現最多的那一行為準
    if not slots:
        return []
    ref = sorted(slots, key=lambda sl: sl.cy)[len(slots) // 2].cy
    row = [sl for sl in slots if abs(sl.cy - ref) < 0.03 * H]
    row.sort(key=lambda sl: sl.cx)
    dedup: list[Slot] = []
    for sl in row:
        if not dedup or sl.cx - dedup[-1].cx > 0.15 * H:
            dedup.append(sl)
    return dedup


def title_crop(frame: np.ndarray, sl: Slot) -> np.ndarray:
    H = frame.shape[0]
    y0, y1 = int(sl.cy - TITLE_HALF_H * H), int(sl.cy + TITLE_HALF_H * H)
    x0, x1 = int(sl.cx - TITLE_HALF_W * H), int(sl.cx + TITLE_HALF_W * H)
    return frame[max(0, y0):max(0, y1), max(0, x0):max(0, x1)]


DARK_GATE = 0.5      # 卡片標題底是深色：標題區有一半以上是暗的才可能是卡片（實測卡片 0.6~0.97，遊戲畫面 0~0.4）


def looks_like_cards(frame: np.ndarray, layout: list[Slot]) -> int:
    """幾乎不花時間的預先檢查（每格 <1ms）：這個版面的標題位置有幾格「看起來像卡片標題」。
    沒過的就不跑 OCR，平常遊戲畫面完全不會呼叫辨識引擎。"""
    import cv2
    n = 0
    for sl in layout:
        c = title_crop(frame, sl)
        if c.size == 0:
            continue
        small = cv2.resize(c, (64, 8), interpolation=cv2.INTER_AREA)
        v = small.max(axis=2)
        n += float((v < 70).mean()) >= DARK_GATE
    return n


class SlotReader:
    """讀各卡標題，畫面沒變就沿用上次結果（面板開著時大部分時間是靜止的，幾乎不用跑 OCR）。"""

    def __init__(self, ocr: Ocr, cat: Catalogue) -> None:
        self.ocr, self.cat = ocr, cat
        self.cache: dict[tuple[int, int], tuple[np.ndarray, int | None, str]] = {}
        self.texts: list[str] = []

    def read(self, frame: np.ndarray, layout: list[Slot], exclude: set[int] | None = None) -> list[int | None]:
        import cv2
        H = frame.shape[0]
        ids, texts = [], []
        for sl in layout:
            crop = title_crop(frame, sl)
            if crop.size == 0:
                ids.append(None)
                texts.append("")
                continue
            thumb = cv2.resize(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), (96, 12), interpolation=cv2.INTER_AREA).astype(np.int16)
            key = (int(sl.cx), int(sl.cy))
            hit = self.cache.get(key)
            if hit is not None and float(np.abs(hit[0] - thumb).mean()) < 4.0:
                ids.append(hit[1])
                texts.append(hit[2])
                continue
            small, _ = _scale(crop, H)
            txt = self.ocr.read(small)
            aid = self.cat.match(txt)
            self.cache[key] = (thumb, aid, txt)
            ids.append(aid)
            texts.append(txt)
        # 沒對到的卡：同一輪的卡稀有度相同，在「同稀有度、本局還沒出現過」的範圍內放寬比對
        known = [a for a in ids if a]
        if known and None in ids:
            rar = self.cat.rarity(known[0])
            pool = {a for a, v in self.cat.by_id.items()
                    if v.get("rarity") == rar and a not in known and a not in (exclude or set())}
            for i, (a, t) in enumerate(zip(ids, texts)):
                if a is None and t:
                    ids[i] = self.cat.match(t, pool=pool)
                    if ids[i]:
                        key = (int(layout[i].cx), int(layout[i].cy))
                        self.cache[key] = (self.cache[key][0], ids[i], t)
        self.texts = texts
        return ids

    def clear(self) -> None:
        self.cache.clear()


def read_slots(frame: np.ndarray, layout: list[Slot], ocr: Ocr, cat: Catalogue) -> list[int | None]:
    """已知卡片位置：只對每張卡的標題做辨識（快）。"""
    H = frame.shape[0]
    ids = []
    for sl in layout:
        y0, y1 = int(sl.cy - TITLE_HALF_H * H), int(sl.cy + TITLE_HALF_H * H)
        x0, x1 = int(sl.cx - TITLE_HALF_W * H), int(sl.cx + TITLE_HALF_W * H)
        crop = frame[max(0, y0):y1, max(0, x0):x1]
        crop, _ = _scale(crop, H)
        ids.append(cat.match(ocr.read(crop)) if crop.size else None)
    return ids


# 遊戲內實測的版面：卡片中心相對畫面中線的位移（單位 = 畫面高 H），標題高度約 0.40H
TEMPLATES = {
    "3": [-0.341, 0.0, 0.341],
    "4": [-0.545, -0.182, 0.182, 0.545],
}
TITLE_Y = 0.402


def template_layout(W: int, H: int, name: str, title_y: float = TITLE_Y) -> list[Slot]:
    return [Slot(W / 2 + off * H, title_y * H, None) for off in TEMPLATES[name]]


def find_panel(frame: np.ndarray, ocr: Ocr, cat: Catalogue,
               learned: list[tuple[float, float]] | None = None, reader: SlotReader | None = None,
               exclude: set[int] | None = None) -> list[Slot]:
    """快速找面板：依序試「學到的版面」「三張」「四張」。先用 looks_like_cards 過濾，過了才做標題辨識。"""
    H, W = frame.shape[:2]
    candidates = []
    if learned:
        candidates.append([Slot(W / 2 + dx * H, dy * H, None) for dx, dy in learned])
    candidates += [template_layout(W, H, "3"), template_layout(W, H, "4")]
    for layout in candidates:
        if looks_like_cards(frame, layout) < 2:
            continue
        ids = reader.read(frame, layout, exclude) if reader else read_slots(frame, layout, ocr, cat)
        if sum(a is not None for a in ids) >= 2:
            for sl, a in zip(layout, ids):
                sl.aid = a
            return layout
    return []


def card_at(layout: list[Slot], x: float, y: float, H: int) -> int | None:
    """游標 (x,y) 在哪張卡的卡身上（不含重骰按鈕）。"""
    for i, sl in enumerate(layout):
        if abs(x - sl.cx) <= CARD_HALF_W * H and sl.cy + CARD_TOP * H <= y <= sl.cy + CARD_BOTTOM * H:
            return i
    return None


# ---------------------------------------------------------------- Windows helpers
user32 = ctypes.windll.user32
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)   # 實際像素座標，跟截圖一致
except Exception:
    pass

GAME_WINDOW_TITLE = "League of Legends (TM) Client"


def game_client_rect() -> tuple[int, int, int, int] | None:
    hwnd = user32.FindWindowW(None, GAME_WINDOW_TITLE)
    if not hwnd or user32.IsIconic(hwnd):
        return None
    rc = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rc))
    pt = wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    if rc.right < 200 or rc.bottom < 200:
        return None
    return pt.x, pt.y, rc.right, rc.bottom


def cursor_pos() -> tuple[int, int]:
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def left_button_down() -> bool:
    return bool(user32.GetAsyncKeyState(0x01) & 0x8000)


# ---------------------------------------------------------------- HUD augment grid
# 英雄頭像左邊的 2x3 海克斯欄（實測 2560x1600）。座標＝格子左上角，相對畫面中線、單位為畫面高 H。
# 第 1 格（左上）是本局「頭條」效果，不是你選的海克斯；你選的依序填進其餘 5 格。
HUD_COLS = (-0.4513, -0.4044, -0.3575)
HUD_ROWS = (0.9019, 0.9500)
HUD_SIZE = 0.040
HUD_AUG_SLOTS = ((0, 1), (0, 2), (1, 0), (1, 1), (1, 2))


def hud_rect(W: int, H: int, slot: tuple[int, int]) -> tuple[int, int, int]:
    r, c = slot
    return int(W / 2 + HUD_COLS[c] * H), int(HUD_ROWS[r] * H), int(HUD_SIZE * H)


def hud_crop(frame: np.ndarray, slot: tuple[int, int], margin: float = 0.1) -> np.ndarray:
    H, W = frame.shape[:2]
    x, y, s = hud_rect(W, H, slot)
    m = int(s * margin)
    return frame[max(0, y - m):y + s + m, max(0, x - m):x + s + m]


def hud_filled(frame: np.ndarray) -> list[bool]:
    """每個海克斯格子有沒有東西（空格是幾乎純色的暗框）。"""
    import cv2
    out = []
    H, W = frame.shape[:2]
    for slot in HUD_AUG_SLOTS:
        x, y, s = hud_rect(W, H, slot)
        inner = frame[y + s // 10:y + s - s // 10, x + s // 10:x + s - s // 10]
        if inner.size == 0:
            out.append(False)
            continue
        g = cv2.cvtColor(inner, cv2.COLOR_BGR2GRAY)
        out.append(g.std() > 32 and cv2.Canny(g, 50, 150).mean() > 25)
    return out


class IconMatcher:
    """用圖示比對 HUD 格子裡的海克斯。官方圖示 + 本機學到的（實際遊戲截下來的）圖示。"""

    def __init__(self) -> None:
        self.icon_dir = ICONS
        self.learned_dir = LEARNED
        self.learned_dir.mkdir(parents=True, exist_ok=True)
        self._raw: dict[tuple[str, int], np.ndarray | None] = {}
        self._sized: dict[tuple[str, int, int], np.ndarray] = {}

    def _load(self, kind: str, aid: int):
        import cv2
        key = (kind, aid)
        if key not in self._raw:
            path = (self.learned_dir if kind == "learned" else self.icon_dir) / f"{aid}.png"
            img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED) if path.exists() else None
            if img is not None and img.ndim == 3 and img.shape[2] == 4:
                a = img[:, :, 3:4] / 255.0
                img = (img[:, :, :3] * a).astype(np.uint8)       # 透明處貼黑底，跟 HUD 一樣
            self._raw[key] = img
        return self._raw[key]

    def score(self, crop: np.ndarray, aid: int, size: int) -> float:
        import cv2
        best = 0.0
        for kind in ("learned", "icon"):
            img = self._load(kind, aid)
            if img is None:
                continue
            for k in ((1.0,) if kind == "learned" else (0.94, 0.97, 1.0, 1.03)):
                sz = max(8, int(size * k))
                key = (kind, aid, sz)
                if key not in self._sized:
                    self._sized[key] = cv2.resize(img, (sz, sz), interpolation=cv2.INTER_AREA)
                t = self._sized[key]
                if t.shape[0] > crop.shape[0] or t.shape[1] > crop.shape[1]:
                    continue
                best = max(best, float(cv2.matchTemplate(crop, t, cv2.TM_CCOEFF_NORMED).max()))
        return best

    def rank(self, crop: np.ndarray, ids, size: int) -> list[tuple[float, int]]:
        return sorted(((self.score(crop, a, size), a) for a in set(ids)), reverse=True)

    def learn(self, aid: int, frame: np.ndarray, slot: tuple[int, int]) -> None:
        import cv2
        H, W = frame.shape[:2]
        x, y, s = hud_rect(W, H, slot)
        cv2.imwrite(str(self.learned_dir / f"{aid}.png"), frame[y:y + s, x:x + s])
        for k in [k for k in self._raw if k == ("learned", aid)]:
            del self._raw[k]
        for k in [k for k in self._sized if k[:2] == ("learned", aid)]:
            del self._sized[k]


# ---------------------------------------------------------------- mouse watcher
class MouseWatcher(threading.Thread):
    """面板開著時每 20ms 看一次游標與左鍵（唯讀 Win32 查詢，不掛 hook、不送輸入）。
    記下最後一次「點在哪張卡」與「游標停在哪張卡」。"""

    def __init__(self, tracker: "AugmentTracker") -> None:
        super().__init__(daemon=True, name="mouse-watcher")
        self.t = tracker
        self.last_click: tuple[float, int, int] | None = None     # (time, augment id 或 -1, 卡片 index)
        self.last_hover: tuple[float, int] | None = None
        self._was_down = False

    def run(self) -> None:
        while True:
            try:
                self._step()
            except Exception:
                log.exception("滑鼠追蹤錯誤")
                time.sleep(1)
            time.sleep(0.02 if self.t._layout else 0.1)   # 面板開著才需要 20ms 一次

    def _step(self) -> None:
        layout, offers, rect = self.t.panel_snapshot()
        down = left_button_down()
        if layout and rect:
            x0, y0, _, h = rect
            cx, cy = cursor_pos()
            idx = card_at(layout, cx - x0, cy - y0, h)
            aid = offers[idx] if idx is not None and idx < len(offers) else None
            now = time.time()
            if idx is not None:
                self.last_hover = (now, aid if aid else -1 - idx)
            if down and not self._was_down and idx is not None:
                self.last_click = (now, aid if aid else -1, idx)
                log.info("點了第 %d 張卡（%s）", idx + 1, self.t.cat.name(aid) if aid else "未辨識")
                self.t.mark_pending(now, aid if aid else -1, idx)   # 浮層立刻收起，不等畫面辨識
        self._was_down = down


# ---------------------------------------------------------------- screen grab
class Grabber:
    """每個執行緒重用同一個 mss（每次新建要 150ms 以上，重用只要幾 ms）。"""

    def __init__(self) -> None:
        self._local = threading.local()

    def grab(self, rect) -> np.ndarray:
        sct = getattr(self._local, "sct", None)
        if sct is None:
            import mss
            sct = self._local.sct = mss.mss()
        x, y, w, h = rect
        img = np.asarray(sct.grab({"left": x, "top": y, "width": w, "height": h}))
        return img[:, :, :3].copy()   # BGRA -> BGR

    def grab_rows(self, rect, bands: list[tuple[float, float]]) -> np.ndarray:
        """只截幾條橫帶（單位＝畫面高），其餘留黑。座標跟整張截圖一樣，後面的程式不用改。
        全畫面 2560x1600 約 50ms；只截標題那一條約 1/7 的面積。"""
        sct = getattr(self._local, "sct", None)
        if sct is None:
            import mss
            sct = self._local.sct = mss.mss()
        x, y, w, h = rect
        buf = getattr(self._local, "buf", None)
        if buf is None or buf.shape[:2] != (h, w):
            buf = self._local.buf = np.zeros((h, w, 3), np.uint8)
        else:
            buf[:] = 0
        for y0, y1 in bands:
            r0, r1 = max(0, int(y0 * h)), min(h, int(y1 * h))
            if r1 > r0:
                img = np.asarray(sct.grab({"left": x, "top": y + r0, "width": w, "height": r1 - r0}))
                buf[r0:r1] = img[:, :, :3]
        return buf.copy()


def lower_priority() -> None:
    """整個程式降到「低於一般」優先權：遊戲要 CPU 時一定先給遊戲（辨識慢一點沒關係）。"""
    try:
        BELOW_NORMAL = 0x4000
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        k32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        if not k32.SetPriorityClass(k32.GetCurrentProcess(), BELOW_NORMAL):
            log.warning("無法調低優先權")
    except Exception:
        log.debug("lower_priority failed", exc_info=True)


# ---------------------------------------------------------------- tracker
@dataclass
class GameInfo:
    in_game: bool = False
    mayhem: bool = False
    level: int = 0
    dead: bool = False
    game_time: float = 0.0


@dataclass
class TrackerState:
    picks: list[int | None] = field(default_factory=list)   # None = 有選但認不出來
    offers: list[int | None] = field(default_factory=list)
    pick_texts: list[str] = field(default_factory=list)      # 選的那張卡 OCR 讀到的字（之後補正時用來學對照）


class AugmentTracker(threading.Thread):
    """選項：OCR 卡片標題。選擇：點了哪張卡＋面板關閉／換輪。沒讀到名稱的卡用 HUD 圖示補。"""

    def __init__(self, cat: Catalogue | None = None) -> None:
        super().__init__(daemon=True, name="augment-tracker")
        self.cat = cat or Catalogue()
        self.icons = IconMatcher()
        self.ocr: Ocr | None = None
        self.reader: SlotReader | None = None
        self._loading = False
        self.grabber = Grabber()
        self.mouse = MouseWatcher(self)
        self.info = GameInfo()
        self.state = TrackerState()
        self._lock = threading.Lock()
        self._last_game_time = 0.0
        self._last_dead_at = 0.0
        self._layout: list[Slot] = []
        self._rect = None
        self._round_offers: set[int] = set()     # 這一輪出現過的選項（含被重骰掉的）
        self._seen_offers: set[int] = set()      # 整局出現過的選項（同一個海克斯只會出現一次）
        self._hud_before: list[bool] | None = None
        self._panel_opened_at = 0.0
        self._game_start = 0.0
        self._champion = ""
        self._miss_saved = 0
        self._last_miss_save = 0.0
        self._state_file = AUG_STATE
        self._layout_file = AUG_LAYOUT
        self._learned = json.loads(self._layout_file.read_text()) if self._layout_file.exists() else None
        self._last_full_detect = 0.0
        self._last_hud_resolve = 0.0
        self._gate_fail = 0
        self._quiet_until = 0.0
        self._last_poll = 0.0
        self._debug_dir = DEBUG
        self.external_feed = False      # True = 由外部呼叫 update_game()，自己不輪詢 2999
        self._pending: tuple[float, int, int] | None = None   # 剛點了卡、還沒從畫面確認：(時間, 海克斯 id 或 -1, index)
        self.on_change = None           # 狀態一變就叫（hub 立刻重算，不等下一輪 0.5 秒）

    def start(self) -> None:
        super().start()
        self.mouse.start()
        if not self.external_feed:          # 自己輪詢（舊用法）：一開始就載入
            self.prepare()

    def prepare(self) -> None:
        """預先載入 OCR 引擎（約 1~4 秒，背景執行）。由 hub 在進選角／遊戲中時呼叫，可重複呼叫。"""
        if self.ocr is not None or self._loading:
            return
        self._loading = True
        threading.Thread(target=self._warm, daemon=True, name="ocr-warmup").start()

    def release(self) -> None:
        """沒在玩時釋放 OCR 引擎（約 200 MB）。可重複呼叫。"""
        if self.ocr is None or self._loading or self.info.in_game:
            return
        with self._lock:
            self.ocr, self.reader = None, None
        import gc
        gc.collect()
        log.info("離開遊戲，已釋放 OCR 引擎")

    def _warm(self) -> None:
        try:
            t = time.time()
            ocr = Ocr()
            ocr.warmup()
            self.reader = SlotReader(ocr, self.cat)
            self.ocr = ocr
            log.info("OCR 引擎已預先載入（%.1f 秒）", time.time() - t)
        except Exception:
            log.exception("OCR 引擎載入失敗")
        finally:
            self._loading = False

    # --- 手動補正（主視窗）
    def set_pick(self, index: int, aid: int) -> bool:
        """把第 index 個海克斯設成 aid（認不出來的「？」或漏抓的都可以補）。會順便學 OCR 對照。"""
        if aid not in self.cat.by_id or index < 0 or index >= MAX_AUGMENTS:
            return False
        with self._lock:
            picks, texts = self.state.picks, self.state.pick_texts
            if aid in picks and picks.index(aid) != index:
                return False
            while len(picks) <= index:
                picks.append(None)
            while len(texts) < len(picks):
                texts.append("")
            picks[index] = aid
            if texts[index]:
                self.cat.add_alias(texts[index], aid)
            self._save()
        log.info("手動補正：第 %d 個海克斯 = %s", index + 1, self.cat.name(aid))
        return True

    def remove_pick(self, index: int) -> bool:
        with self._lock:
            if not 0 <= index < len(self.state.picks):
                return False
            self.state.picks.pop(index)
            if index < len(self.state.pick_texts):
                self.state.pick_texts.pop(index)
            self._save()
        return True

    def mark_pending(self, t: float, aid: int, idx: int) -> None:
        """點了某張卡：先當作選了，介面立刻收起選項浮層；畫面確認（面板關閉／換輪）後才正式記錄。
        點了卻沒選到（面板 PENDING_TIMEOUT 秒後還在、選項沒變）就把浮層放回來。"""
        with self._lock:
            if not self._layout or self._pending:
                return
            self._pending = (t, aid, idx)
        self._notify()

    def _notify(self) -> None:
        cb = self.on_change
        if cb:
            try:
                cb()
            except Exception:
                log.debug("on_change failed", exc_info=True)

    # --- shared
    def panel_snapshot(self):
        with self._lock:
            return list(self._layout), list(self.state.offers), self._rect

    def update_game(self, game: dict | None) -> None:
        with self._lock:
            if not game:
                self.info = GameInfo()
                return
            gd = game.get("gameData", {})
            act = game.get("activePlayer", {})
            me_id = act.get("riotId") or act.get("summonerName")
            me = next((p for p in game.get("allPlayers", [])
                       if me_id in (p.get("riotId"), p.get("summonerName"))), {})
            gt = float(gd.get("gameTime", 0))
            start = time.time() - gt
            champ = me.get("championName", "")
            if gt + 5 < self._last_game_time or (self._game_start and abs(start - self._game_start) > 60):
                self._reset("new game")
            if not self._game_start:
                self._game_start, self._champion = start, champ
                self._restore(start, champ)
            self._last_game_time = gt
            dead = bool(me.get("isDead"))
            if self.info.dead and not dead:
                self._last_dead_at = time.time()
            if dead and not self.info.dead:
                self._died_at = time.time()
            self.info = GameInfo(True, gd.get("gameMode") == "KIWI", int(act.get("level", 0)), dead, gt)

    def snapshot(self) -> dict:
        """給介面：已選、目前選項、卡片位置（遊戲畫面像素）、本局出現過的選項。"""
        with self._lock:
            rect = self._rect
            picks, offers, layout = list(self.state.picks), list(self.state.offers), self._layout
            if self._pending:            # 剛點了卡：選項先收起，點的那個先放進已選
                offers, layout = [], []
                aid = self._pending[1]
                if aid > 0 and aid not in picks:
                    picks.append(aid)
            return {
                "picks": picks,
                "offers": offers,
                "slots": [{"cx": s.cx, "cy": s.cy} for s in layout],
                "frame": {"w": rect[2], "h": rect[3]} if rect else None,
                "seen": sorted(self._seen_offers),
                "expected": self._expected() if self.info.in_game else 0,
            }

    def picks(self) -> list[int]:
        with self._lock:
            return [a for a in self.state.picks if a]

    def pick_list(self) -> list[dict]:
        """給 Discord 顯示用：[{name, icon}]，認不出來的顯示「？」。"""
        with self._lock:
            return [{"name": self.cat.name(a) if a else "？", "icon": self.cat.icon(a) if a else None}
                    for a in self.state.picks]

    # --- internals
    def _restore(self, start: float, champ: str) -> None:
        """程式中途重啟：同一局（開始時間差 < 60 秒、同英雄）就把已記錄的海克斯接回來。"""
        try:
            old = json.loads(self._state_file.read_text(encoding="utf-8"))
        except Exception:
            return
        if old.get("champion") == champ and abs(old.get("game_start", 0) - start) < 60 and old.get("picks"):
            self.state.picks = [p.get("id") for p in old["picks"]]
            self.state.pick_texts = [p.get("ocr", "") for p in old["picks"]]
            log.info("接續同一局的海克斯：%s", "、".join(p.get("name", "？") for p in old["picks"]))
        else:
            self._save()

    def _reset(self, why: str) -> None:
        log.info("海克斯狀態重置（%s）", why)
        self._game_start, self._champion = 0.0, ""
        self.state = TrackerState()
        self._layout = []
        self._pending = None
        self._round_offers = set()
        self._seen_offers = set()
        self._hud_before = None
        self._miss_saved = 0
        self._gate_fail = 0
        if self.reader:
            self.reader.clear()
        self._save()

    def _save(self) -> None:
        data = {"game_start": round(self._game_start), "champion": self._champion,
                "picks": [{"id": a, "name": self.cat.name(a) if a else "？",
                           "ocr": self.state.pick_texts[i] if i < len(self.state.pick_texts) else ""}
                          for i, a in enumerate(self.state.picks)],
                "offers": [self.cat.name(a) if a else None for a in self.state.offers]}
        self._state_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def _expected(self) -> int:
        return 1 + sum(self.info.level >= lv for lv in PICK_LEVELS)

    def _panel_possible(self) -> bool:
        i = self.info
        if self._layout:
            return True
        # 只要還有海克斯沒選就一直看：面板可以先收起來、活著的時候再打開，
        # 以前只在陣亡／剛復活時看，玩家晚一點才打開面板就會整個漏掉。
        # 有 looks_like_cards 預先過濾，平常畫面不會跑 OCR，一直看也幾乎不花 CPU。
        pending = self._expected() > len(self.state.picks)
        return pending or (i.dead and len(self.state.picks) < MAX_AUGMENTS)

    def _grab(self, rect):
        return self.grabber.grab(rect)

    def _debug_save(self, name: str, img: np.ndarray) -> None:
        import cv2
        self._debug_dir.mkdir(exist_ok=True)
        cv2.imwrite(str(self._debug_dir / f"{time.strftime('%H%M%S')}_{name}.png"), img)

    def run(self) -> None:
        while True:
            try:
                self._tick()
            except Exception:
                log.exception("海克斯辨識錯誤")
                time.sleep(5)

    def _poll_api(self) -> None:
        if self.external_feed:
            return
        if time.time() - self._last_poll < 1.0:
            return
        self._last_poll = time.time()
        import requests
        try:
            r = requests.get("https://127.0.0.1:2999/liveclientdata/allgamedata", verify=False, timeout=2)
            game = r.json() if r.status_code == 200 else None
            self.update_game(game if game and "activePlayer" in game else None)
        except Exception:
            self.update_game(None)

    def _tick(self) -> None:
        self._poll_api()
        with self._lock:
            active = self.info.in_game and self.info.mayhem
            panel_possible = active and self._panel_possible()
        if not active:
            with self._lock:
                self._layout, self._rect, self._pending = [], None, None
            time.sleep(1.0)
            return
        rect = game_client_rect()
        if not rect:
            time.sleep(2.0)
            return
        with self._lock:
            self._rect = rect
            unknown = None in self.state.picks
        if not panel_possible:
            # 不用找面板：只在有「？」時，偶爾看 HUD 海克斯欄補認
            if unknown and time.time() - self._last_hud_resolve > 8:
                self._last_hud_resolve = time.time()
                self._resolve_unknown_from_hud(self._grab(rect))
            time.sleep(1.0)
            return
        if self.ocr is None or self.reader is None:
            self.prepare()           # 保險：正常情況 hub 在選角時就叫過了
            time.sleep(0.5)
            return
        frame = self.grabber.grab_rows(rect, self._bands())
        self._check_hud(frame)
        sig = self._ui_sig()
        self._check_panel(frame)
        if self._ui_sig() != sig:
            self._notify()
        # 剛點了卡：0.1 秒一次確認面板關了沒（只截標題橫帶，畫面沒變不跑 OCR）
        time.sleep(0.1 if self._pending else 0.3 if self._layout else 0.4)

    def _ui_sig(self):
        with self._lock:
            return (tuple(self.state.offers), tuple(self.state.picks), self._pending is not None)

    def _bands(self) -> list[tuple[float, float]]:
        """要截的橫帶：卡片標題那一條（含學到的版面）；面板開著時再加 HUD 海克斯欄。"""
        ys = [TITLE_Y] + [dy for _, dy in (self._learned or [])]
        bands = [(min(BAND_Y[0], min(ys) - 0.03), max(BAND_Y[1], max(ys) + 0.03))]
        if self._layout:
            bands.append((HUD_ROWS[0] - 0.01, min(1.0, HUD_ROWS[1] + HUD_SIZE + 0.01)))
        return bands

    # --- 選擇
    def _check_hud(self, frame: np.ndarray) -> None:
        """HUD 海克斯欄只當輔助：面板開著時記下各格狀態，選完後拿來找「新出現的那格」。
        （左下那區會在「屬性」與「海克斯」兩個分頁間切換，所以不能單靠格數判斷有沒有選。）"""
        if self._layout:
            self._hud_before = hud_filled(frame)

    def _on_round_end(self, why: str) -> None:
        """面板關閉或換下一輪時呼叫（已持有 self._lock）：最近一次點卡 = 選了那張。"""
        click = self.mouse.last_click
        self.mouse.last_click = None
        self._pending = None
        if not click or click[0] < self._panel_opened_at - 0.5 or time.time() - click[0] > 4:
            log.info("%s，沒有點卡片（隱藏面板或還沒選）", why)
            return
        aid, idx = click[1], click[2]
        how = "點擊"
        if aid <= 0:
            # 沒讀到名稱：先記成「？」，背景等 HUD 出現後用圖示比對補上（不卡住辨識迴圈）
            aid, how = None, "點了沒讀到名稱的卡，稍後用 HUD 圖示比對"
            threading.Thread(target=self._identify_later, args=(len(self.state.picks), set(self._round_offers),
                                                                  list(self._hud_before or [])), daemon=True).start()
        if aid in self.state.picks and aid is not None:
            return
        self.state.picks.append(aid)
        texts = self.reader.texts if self.reader else []
        self.state.pick_texts.append(texts[idx] if idx < len(texts) else "")
        while len(self.state.pick_texts) < len(self.state.picks):
            self.state.pick_texts.insert(0, "")
        if aid and self.state.pick_texts[-1]:
            self.cat.add_alias(self.state.pick_texts[-1], aid)   # HUD 補認成功：記下這次 OCR 讀成什麼
        self._round_offers = set()
        log.info("選了海克斯：%s（%s第 %d 張）", self.cat.name(aid) if aid else "？", how, idx + 1)
        self._save()
        if aid:
            threading.Thread(target=self._learn_later, args=(aid,), daemon=True).start()

    def _new_hud_slots(self, frame) -> list[int]:
        before = getattr(self, "_hud_before", None) or [False] * len(HUD_AUG_SLOTS)
        return [i for i, (b, a) in enumerate(zip(before, hud_filled(frame))) if a and not b]

    def _identify_later(self, index: int, round_offers: set[int], hud_before: list[bool]) -> None:
        try:
            aid = self._identify_from_hud(round_offers, hud_before)
            if aid:
                self.set_pick(index, aid)
                self._notify()
        except Exception:
            log.debug("HUD identify failed", exc_info=True)

    def _identify_from_hud(self, round_offers: set[int], hud_before: list[bool]) -> int | None:
        """點到的那張卡沒讀到名稱：看 HUD 新出現的格子，跟同稀有度、本局還沒出現過的海克斯比圖示。"""
        time.sleep(1.0)
        frame = self._grab(self._rect)
        H, W = frame.shape[:2]
        with self._lock:
            picked = {a for a in self.state.picks if a}
            seen = set(self._seen_offers)
        rarity = {self.cat.by_id.get(a, {}).get("rarity") for a in round_offers} - {None}
        pool = [a for a, v in self.cat.by_id.items()
                if (not rarity or v.get("rarity") in rarity) and a not in seen and a not in picked]
        before = hud_before or [False] * len(HUD_AUG_SLOTS)
        for i in [i for i, (b, a) in enumerate(zip(before, hud_filled(frame))) if a and not b]:
            slot = HUD_AUG_SLOTS[i]
            ranked = self.icons.rank(hud_crop(frame, slot), pool, hud_rect(W, H, slot)[2])
            if ranked:
                (s1, a1), s2 = ranked[0], (ranked[1][0] if len(ranked) > 1 else 0.0)
                log.info("HUD 圖示比對：%s", "、".join(f"{self.cat.name(a)} {s:.2f}" for s, a in ranked[:4]))
                if s1 >= 0.8 and s1 - s2 >= 0.03:
                    self.icons.learn(a1, frame, slot)
                    return a1
            self._debug_save("hud_unknown", hud_crop(frame, slot, margin=0.5))
        return None

    def _resolve_unknown_from_hud(self, frame: np.ndarray) -> None:
        """已選但是「？」的海克斯：HUD 海克斯欄是照選的順序排，第 i 個就在第 i 格，拿圖示比對補上。
        只在 HUD 顯示的是「海克斯」分頁（格數剛好等於已選數）時才比，比不出把握就不動。"""
        filled = hud_filled(frame)
        with self._lock:
            picks = list(self.state.picks)
        if sum(filled) != len(picks) or not all(filled[:len(picks)]):
            return
        H, W = frame.shape[:2]
        known = {a for a in picks if a}
        pool = [a for a in self.cat.by_id if a not in known]
        for i, a in enumerate(picks):
            if a is not None or i >= len(HUD_AUG_SLOTS):
                continue
            slot = HUD_AUG_SLOTS[i]
            ranked = self.icons.rank(hud_crop(frame, slot), pool, hud_rect(W, H, slot)[2])
            if len(ranked) < 2:
                continue
            (s1, a1), (s2, _) = ranked[0], ranked[1]
            if s1 >= 0.85 and s1 - s2 >= 0.05:
                log.info("HUD 補認第 %d 個海克斯：%s（%.2f）", i + 1, self.cat.name(a1), s1)
                self.icons.learn(a1, frame, slot)
                self.set_pick(i, a1)

    def _learn_later(self, aid: int) -> None:
        """選完後把 HUD 上實際的圖示存起來（只在剛好有一格新出現、且圖示夠像時）。"""
        try:
            time.sleep(1.5)
            frame = self._grab(self._rect)
            H, W = frame.shape[:2]
            new = self._new_hud_slots(frame)
            if len(new) != 1:
                return
            slot = HUD_AUG_SLOTS[new[0]]
            score = self.icons.score(hud_crop(frame, slot), aid, hud_rect(W, H, slot)[2])
            if score >= 0.6 or not (self.icons.learned_dir / f"{aid}.png").exists():
                self.icons.learn(aid, frame, slot)
        except Exception:
            log.debug("learn icon failed", exc_info=True)

    # --- 選項：卡片標題 OCR
    def _check_panel(self, frame: np.ndarray) -> None:
        if not self._layout:
            if time.time() < self._quiet_until:
                return
            slots = find_panel(frame, self.ocr, self.cat, self._learned, self.reader, self._seen_offers)
            if len(slots) < 2:
                self._maybe_save_miss()
                # 看起來像卡片、卻讀不出 2 張以上：可能版面變了（解析度／介面縮放）。
                # 完整偵測現在約 2~3 秒，背景低優先權跑、而且 2 分鐘最多一次。
                if self._any_card_like(frame):
                    # 預先過濾放行了、OCR 卻讀不到（例如陣亡的灰階畫面剛好很暗）：1 秒內先不再跑 OCR
                    self._quiet_until = time.time() + 1.0
                    self._gate_fail += 1
                    if self._gate_fail >= 4 and time.time() - self._last_full_detect > 120:
                        self._last_full_detect = time.time()
                        threading.Thread(target=self._relearn_layout, args=(frame,), daemon=True).start()
            if len(slots) >= 2:
                with self._lock:
                    self._layout = slots
                    self._panel_opened_at = time.time()
                    self.mouse.last_click = None
                    self.state.offers = [s.aid for s in slots]
                    self._note_offers(self.state.offers)
                    self._save()
                log.info("偵測到海克斯選擇：%s", "、".join(self.cat.name(a) if a else "？" for a in self.state.offers))
                self._gate_fail = 0
                if None in self.state.offers:
                    self._save_unread(frame, slots)
            return

        ids = self.reader.read(frame, self._layout, self._seen_offers)
        if not any(ids) and not self._pending:
            # 沒點卡卻讀不到：可能只是一瞬間被擋住，0.15 秒後再確認一次（不持有鎖，介面不會被卡住）
            time.sleep(0.15)
            if any(self.reader.read(self._grab(self._rect), self._layout, self._seen_offers)):
                return
        with self._lock:
            old = self.state.offers
            pend = self._pending
            if not any(ids):
                self._on_round_end("海克斯面板關閉")
                self._layout = []
                self.state.offers = []
                self._save()
                return
            changed = [i for i, (a, b) in enumerate(zip(old, ids)) if b is not None and a != b]
            if len(changed) >= 2 and len(old) == len(ids):
                self._on_round_end("換下一輪")
                self._panel_opened_at = time.time()
                log.info("新一輪海克斯：%s", "、".join(self.cat.name(a) if a else "？" for a in ids))
                self.state.offers = ids
            elif changed:
                for i in changed:
                    log.info("重骰：%s → %s", self.cat.name(old[i]) if old[i] else "?", self.cat.name(ids[i]))
                    self.state.offers[i] = ids[i]
                self._pending = None      # 點的是重骰（卡片換了一張），不是選
            elif pend and time.time() - pend[0] > PENDING_TIMEOUT:
                log.info("點了卡但 %.1f 秒後面板還在：當作沒選，浮層放回來", PENDING_TIMEOUT)
                self._pending = None
                return
            else:
                return
            self._note_offers(self.state.offers)
            self._save()

    def _any_card_like(self, frame: np.ndarray) -> bool:
        H, W = frame.shape[:2]
        return any(looks_like_cards(frame, template_layout(W, H, n)) >= 2 for n in TEMPLATES)

    def _relearn_layout(self, frame: np.ndarray) -> None:
        """完整偵測（偵測＋辨識整條）找出卡片位置，學成新版面。"""
        try:
            t = time.time()
            slots = detect_panel(frame, self.ocr, self.cat)
            log.info("重新偵測卡片版面（%.1f 秒）：找到 %d 張", time.time() - t, len(slots))
            if len(slots) >= 2:
                H, W = frame.shape[:2]
                self._learned = [((s.cx - W / 2) / H, s.cy / H) for s in slots]
                self._layout_file.write_text(json.dumps(self._learned), encoding="utf-8")
                log.info("學到新的卡片版面：%s", self._learned)
            else:
                self._debug_save("layout_unknown", frame)
        except Exception:
            log.exception("重新偵測版面失敗")

    def _save_unread(self, frame: np.ndarray, slots: list[Slot]) -> None:
        """讀不出名稱的卡：存標題小圖＋OCR 文字到 userdata/review/，事後可以人工標註。"""
        import cv2
        texts = self.reader.texts if self.reader else []
        for i, sl in enumerate(slots):
            if sl.aid is None:
                name = f"{time.strftime('%m%d_%H%M%S')}_{i + 1}.png"
                cv2.imwrite(str(REVIEW / name), title_crop(frame, sl))
                (REVIEW / (name[:-4] + ".txt")).write_text(texts[i] if i < len(texts) else "", encoding="utf-8")
                log.info("第 %d 張卡讀不出名稱（OCR：「%s」），已存 review/%s", i + 1, texts[i] if i < len(texts) else "", name)

    def _maybe_save_miss(self) -> None:
        """該有海克斯面板（陣亡且還有沒選的）卻找不到時，每 8 秒存一張小圖，方便事後找原因。"""
        import cv2
        i = self.info
        if not (i.dead and self._expected() > len(self.state.picks)):
            return
        # 剛陣亡的前 12 秒密集存（每 1.5 秒），之後每 8 秒；一局最多 40 張
        gap = 1.5 if time.time() - getattr(self, "_died_at", 0) < 12 else 8
        if self._miss_saved >= 40 or time.time() - self._last_miss_save < gap:
            return
        self._last_miss_save = time.time()
        self._miss_saved += 1
        frame = self._grab(self._rect)
        small = cv2.resize(frame, (frame.shape[1] // 2, frame.shape[0] // 2), interpolation=cv2.INTER_AREA)
        self._debug_dir.mkdir(exist_ok=True)
        name = f"{time.strftime('%H%M%S')}_miss_lv{i.level}.jpg"
        cv2.imwrite(str(self._debug_dir / name), small, [cv2.IMWRITE_JPEG_QUALITY, 80])
        log.info("陣亡中、應該有海克斯可選，但沒找到面板（已存 debug/%s）", name)

    def _note_offers(self, ids) -> None:
        for a in ids:
            if a:
                self._round_offers.add(a)
                self._seen_offers.add(a)
