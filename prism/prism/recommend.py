"""把公開資料整理成介面要顯示的東西。

只用選取率與 arammayhem 的英雄×海克斯組合標籤，不顯示也不計算任何勝率
（Riot 開發者政策：產品不得顯示海克斯勝率）。介面用語是「參考」，不是「替你決定」。
"""
from __future__ import annotations

from .data import DATASET

# arammayhem 組合類型 → (顯示名稱, 卡片上的短標, 排序；越小越前面)
COMBO = {
    "god": ("神級組合", "神", 1),
    "strong": ("強力組合", "強", 2),
    "blackTech": ("黑科技", "奇", 3),
    "entertainment": ("娛樂向", "樂", 4),
    "combo": ("一般組合", "組", 6),       # arammayhem 有列、但沒標類型
    "trap": ("陷阱", "坑", 8),
    "bug": ("已知錯誤", "錯", 9),
}
RARITY_TW = {"silver": "白銀", "gold": "黃金", "prismatic": "稜鏡"}


def aug_brief(aid: int) -> dict:
    a = DATASET.augments.get(aid, {})
    return {"id": aid, "name": a.get("name", "？"), "icon": a.get("iconUrl"), "rarity": a.get("rarityName", "")}


def item_brief(iid: int) -> dict:
    i = DATASET.item(iid)
    return {"id": iid, "name": i.get("name", ""), "icon": i.get("iconUrl"), "price": i.get("priceTotal", 0)}


def champ_brief(cid: int) -> dict | None:
    c = DATASET.champions.get(cid)
    if not c:
        return None
    s = c.get("stats") or {}
    return {"id": cid, "name": c["name"], "title": c.get("title", ""), "icon": c.get("iconUrl"), "alias": c["alias"],
            "pr": s.get("pickRate"), "prRank": s.get("pickRateRank")}


def _combo_of(cid: int | None, aid: int) -> tuple[str, list[int]] | None:
    """這隻英雄含有這個海克斯的組合中，類型最好的一個：(type, 組合內的海克斯)。"""
    best = None
    for c in DATASET.champion_combos(cid) if cid else []:
        if aid not in c["augs"]:
            continue
        for t in (c["types"] or ["combo"]):
            if t in COMBO and (best is None or COMBO[t][2] < COMBO[best[0]][2]):
                best = (t, c["augs"])
    return best


def _pop(aid: int) -> dict:
    s = (DATASET.augments.get(aid) or {}).get("stats") or {}
    return {"pr": s.get("pickRate"), "prRank": s.get("rarityRank"), "prTotal": s.get("rarityTotal")}


def verdicts(cid: int | None, offers: list[int | None]) -> list[dict | None]:
    """每張卡的參考資訊：這隻英雄的組合標籤（若有）、同稀有度的選取率名次；標出最值得參考的一張。"""
    out = []
    for aid in offers:
        if not aid:
            out.append(None)
            continue
        combo = _combo_of(cid, aid)
        pop = _pop(aid)
        if combo:
            label, short, order = COMBO[combo[0]]
            word = label + ("・多件組合" if len(combo[1]) > 1 else "")
        else:
            label, order = "", 5
            # 一個字的熱門度（卡片左上角那格只放得下一個字）：同稀有度前 1/4 熱、後 1/4 冷
            q = pop["prRank"] / pop["prTotal"] if pop["prRank"] and pop["prTotal"] else None
            short = "–" if q is None else "熱" if q <= 0.25 else "冷" if q > 0.75 else "中"
            word = f"{pop['pr']:.1f}%" if pop["pr"] is not None else "沒有資料"
        out.append({**aug_brief(aid), **pop, "combo": combo[0] if combo else None, "comboLabel": label,
                    "tier": short, "tierNum": order, "tierWord": word, "own": bool(combo)})
    scored = [v for v in out if v and v["tierNum"] < 8]
    if scored:
        min(scored, key=lambda v: (v["tierNum"], v["prRank"] or 999))["best"] = True
    return out


def side_list(cid: int | None, rarity: str, offers: list[int | None], seen: list[int], limit: int = 10) -> list[dict]:
    """這輪稀有度的海克斯：先列這隻英雄的組合（陷阱除外），再依選取率；標出「在選項中」「本局已出現」。"""
    offer_set = {a for a in offers if a}
    seen_set = set(seen) - offer_set
    rows = []
    for a in DATASET.augments.values():
        if rarity and a["rarityName"] != rarity:
            continue
        combo = _combo_of(cid, a["id"])
        pop = _pop(a["id"])
        if pop["pr"] is None and a["id"] not in offer_set:
            continue
        rows.append({**aug_brief(a["id"]), **pop, "offer": a["id"] in offer_set, "gone": a["id"] in seen_set,
                     "combo": combo[0] if combo else None, "comboLabel": COMBO[combo[0]][0] if combo else "",
                     "tier": f"{pop['pr']:.1f}%" if pop["pr"] is not None else "–",
                     "_k": (COMBO[combo[0]][2] if combo else 5, pop["prRank"] or 999)})
    rows = [r for r in rows if r["_k"][0] < 8 or r["offer"]]
    rows.sort(key=lambda r: r["_k"])
    top = rows[:limit] + [r for r in rows[limit:] if r["offer"]]
    for r in top:
        r.pop("_k", None)
    return top


def top_augments(cid: int | None, n: int = 5) -> list[dict]:
    """選角時看的前 n 名：先列 arammayhem 整理的這隻英雄單一海克斯組合（陷阱、已知錯誤除外），
    不夠再用全英雄選取率最高的補（標「熱門」）。不含勝率。"""
    rows, seen = [], set()
    g = guide(cid) if cid else None
    for a in (g or {}).get("augments", []):
        if a["order"] < 8 and a["id"] not in seen:
            rows.append({**aug_brief(a["id"]), "pr": a.get("pr"), "label": a["label"], "type": a["type"]})
            seen.add(a["id"])
    for t in (g or {}).get("trios", []):          # 多海克斯組合裡的成員
        if t["order"] >= 8:
            continue
        for a in t["augs"]:
            if a["id"] not in seen:
                rows.append({**a, "pr": _pop(a["id"])["pr"], "label": t["label"] + "成員", "type": t["type"]})
                seen.add(a["id"])
    pool = sorted((a for a in DATASET.augments.values() if (a.get("stats") or {}).get("pickRate") is not None),
                  key=lambda a: -a["stats"]["pickRate"])
    for a in pool:
        if len(rows) >= n:
            break
        if a["id"] not in seen:
            rows.append({**aug_brief(a["id"]), "pr": a["stats"]["pickRate"], "label": "全英雄熱門", "type": "popular"})
            seen.add(a["id"])
    return rows[:n]


def codex_list() -> list[dict]:
    """海克斯圖鑑：本模式全部海克斯（名稱、圖示、稀有度、選取率、效果說明）。不含勝率。"""
    out = []
    for a in DATASET.augments.values():
        s = a.get("stats") or {}
        out.append({"id": a["id"], "name": a["name"], "icon": a.get("iconUrl"), "rarity": a.get("rarityName", ""),
                    "tier": "–", "tierNum": 9, "pr": s.get("pickRate"), "wr": None, "desc": a.get("description") or ""})
    return out


def codex_detail(aid: int) -> dict | None:
    a = DATASET.augments.get(aid)
    if not a:
        return None
    s = a.get("stats") or {}
    champs = []
    for cid, combos in DATASET.combos.items():
        types = [t for c in combos if aid in c["augs"] for t in (c["types"] or ["combo"]) if t in COMBO and COMBO[t][2] < 8]
        b = champ_brief(cid) if types else None
        if b:
            best = min(types, key=lambda t: COMBO[t][2])
            champs.append({"id": cid, "name": b["name"], "icon": b["icon"], "label": COMBO[best][0], "_o": COMBO[best][2]})
    champs.sort(key=lambda c: (c["_o"], c["name"]))
    for c in champs:
        c.pop("_o")
    rn = {"silver": "白銀", "gold": "黃金", "prismatic": "稜鏡"}.get(a.get("rarityName"), "")
    rank = f"{rn}第 {s['rarityRank']} 名" if s.get("rarityRank") else ""
    return {"id": aid, "name": a["name"], "icon": a.get("iconUrl"), "rarity": a.get("rarityName", ""),
            "tier": f"{s['pickRate']:.1f}%" if s.get("pickRate") is not None else "–", "tierWord": rank, "tierLabel": "選取率",
            "pr": s.get("pickRate"), "wr": None, "desc": a.get("description") or "", "tooltip": "",
            "top": champs[:16], "topLabel": "有整理組合的英雄", "url": a.get("url")}


def guide(cid: int) -> dict | None:
    """英雄頁：選取率＋arammayhem 整理的組合（單一海克斯與多海克斯組合）。"""
    c = champ_brief(cid)
    if not c:
        return None
    singles, multis = [], []
    for combo in DATASET.champion_combos(cid):
        types = [t for t in (combo["types"] or ["combo"]) if t in COMBO]
        if not types:
            continue
        t = min(types, key=lambda x: COMBO[x][2])
        row = {"type": t, "label": COMBO[t][0], "order": COMBO[t][2], "url": combo.get("url")}
        if len(combo["augs"]) == 1:
            singles.append({**aug_brief(combo["augs"][0]), **_pop(combo["augs"][0]), **row})
        else:
            multis.append({"augs": [aug_brief(a) for a in combo["augs"]], **row})
    singles.sort(key=lambda r: (r["order"], r["prRank"] or 999))
    multis.sort(key=lambda r: (r["order"], len(r["augs"])))
    return {"champion": c, "augments": singles[:16], "trios": multis[:8],
            "core": [], "situational": [], "skill": {"keys": []}, "blogs": []}
