"""海克斯辨識回歸測試（用存下來的截圖，不需要開遊戲）。
    .venv/Scripts/python.exe tools/test_augments.py
"""
import glob
import sys
import tempfile
import time
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prism import augments as A  # noqa: E402
from prism.data import DATASET  # noqa: E402

LDP = Path(__file__).resolve().parents[2] / "lol-discord-presence"
FX = LDP / "tests" / "fixtures"
# 沒有面板的 HUD 截圖：有舊工具的測試圖就用，沒有就用 ui/_test 的遊戲畫面
HUD = FX / "ingame" / "hud_3picks.png"
if not HUD.exists():
    HUD = Path(__file__).resolve().parents[1] / "ui" / "_test" / "ingame_hud.jpg"
fails = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        fails.append(msg)


def main():
    DATASET.load()
    cat = A.Catalogue()
    cat.alias_file = Path(tempfile.mkdtemp()) / "aliases.json"   # 測試不要寫到使用者的對照表
    cat.aliases = {}

    print("1. 預先過濾（看起來像卡片才跑 OCR）")
    panels = [FX / "full-three-cards.png", FX / "pbe-three-cards.jpg", FX / "pbe-four-cards.jpg",
              LDP / "debug" / "screen_cards_quinn.png"]
    others = [p for p in (FX / "ingame" / "hud_3picks.png", FX / "ingame" / "hud_4picks.png", HUD) if p.exists()] + \
        [Path(p) for p in sorted(glob.glob(str(LDP / "debug" / "*_miss_lv*.jpg")))]
    # 本機才有的截圖（debug/）不在版本控制裡：沒有就跳過
    panels = [p for p in panels if p.exists()]
    others = [p for p in others if p.exists()]
    for p in panels:
        f = cv2.imread(str(p))
        H, W = f.shape[:2]
        n = max(A.looks_like_cards(f, A.template_layout(W, H, k)) for k in A.TEMPLATES)
        check(n >= 2, f"{p.name}：有面板 → 通過（{n} 格）")
    for p in others:
        f = cv2.imread(str(p))
        if "miss" in p.name:
            f = cv2.resize(f, (f.shape[1] * 2, f.shape[0] * 2))
        H, W = f.shape[:2]
        n = max(A.looks_like_cards(f, A.template_layout(W, H, k)) for k in A.TEMPLATES)
        if "miss" in p.name:   # 陣亡畫面是灰暗的，可能被放行；之後由 OCR 讀不到＋1 秒冷卻處理，只記錄不算失敗
            print(f"  info {p.name}：陣亡畫面 {'放行' if n >= 2 else '擋下'}（{n} 格）")
        else:
            check(n < 2, f"{p.name}：沒有面板 → 擋下（{n} 格）")

    print("2. 辨識結果")
    ocr = A.Ocr()
    ocr.warmup()
    reader = A.SlotReader(ocr, cat)
    qp = LDP / "debug" / "screen_cards_quinn.png"      # 本機才有的實戰截圖
    if qp.exists():
        quinn = cv2.imread(str(qp))
        lay = A.find_panel(quinn, ocr, cat, reader=reader)
        check([cat.name(s.aid) for s in lay] == ["牙仙", "後座力", "追求力量"], f"葵恩面板：{[cat.name(s.aid) for s in lay]}")
    fp = FX / "full-three-cards.png"     # 第三方截圖，不在公開 repo 裡；有才測
    if fp.exists():
        full = cv2.imread(str(fp))      # 簡中客戶端、舊版本的截圖：結果要跟舊做法一樣
        H, W = full.shape[:2]
        old = A.read_slots(full, A.template_layout(W, H, "3"), ocr, cat)
        lay2 = A.find_panel(full, ocr, cat, reader=A.SlotReader(ocr, cat))
        check([s.aid for s in lay2] == old, f"full-three-cards 與舊做法一致：{[cat.name(s.aid) if s.aid else None for s in lay2]}")
        if not qp.exists():                 # 沒有實戰截圖：快取測試改用這張
            quinn, lay, reader = full, lay2, A.SlotReader(ocr, cat)
            reader.read(quinn, lay)
    if "quinn" not in locals():
        print("  skip 沒有海克斯面板截圖（放到 lol-discord-presence/debug/screen_cards_quinn.png 可測辨識與快取）")
        quinn = None

    print("3. 面板開著、畫面沒變 → 不跑 OCR")
    before = ocr.calls
    t = time.perf_counter()
    for _ in range(20 if quinn is not None else 0):
        reader.read(quinn, lay)
    check(quinn is None or ocr.calls == before, f"20 次讀取，OCR 呼叫 {ocr.calls - before} 次，平均 {(time.perf_counter() - t) / 20 * 1000:.1f} ms")
    hud = cv2.imread(str(HUD))
    before = ocr.calls
    t = time.perf_counter()
    for _ in range(20):
        A.find_panel(hud, ocr, cat, reader=reader)
    check(ocr.calls == before, f"沒有面板時找 20 次，OCR 呼叫 {ocr.calls - before} 次，平均 {(time.perf_counter() - t) / 20 * 1000:.1f} ms")

    print("4. 寬鬆比對與學習對照")
    yaxian = next(a for a, v in cat.by_id.items() if v["name"] == "牙仙")
    houzuo = next(a for a, v in cat.by_id.items() if v["name"] == "後座力")
    check(cat.match("後座カ") is None or cat.match("後座カ") == houzuo, "嚴格比對不會亂對")
    pool = {a for a, v in cat.by_id.items() if v.get("rarity") == cat.rarity(houzuo)}
    check(cat.match("後坐力") is None, "「後坐力」（錯一字）嚴格比對對不到")
    check(cat.match("後坐力", pool=pool) == houzuo, f"寬鬆比對（同稀有度範圍）：後坐力 → {cat.name(cat.match('後坐力', pool=pool) or 0)}")
    cat.add_alias("牙山山", yaxian)
    check(cat.match("牙山山") == yaxian, "學到的對照會被使用")

    print("5. 截圖速度（重用 mss）")
    g = A.Grabber()
    g.grab((0, 0, 2560, 1600))
    t = time.perf_counter()
    for _ in range(10):
        g.grab((0, 0, 2560, 1600))
    print(f"  全畫面截圖平均 {(time.perf_counter() - t) / 10 * 1000:.1f} ms")
    t = time.perf_counter()
    for _ in range(10):
        g.grab_rows((0, 0, 2560, 1600), [(0.33, 0.47)])
    print(f"  只截標題橫帶平均 {(time.perf_counter() - t) / 10 * 1000:.1f} ms")

    print("\n" + ("全部通過" if not fails else f"{len(fails)} 項失敗"))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
