"""遊戲資料：只用公開、免金鑰、允許轉用的來源，下載後存在本機。

| 來源 | 內容 | 授權／性質 |
|---|---|---|
| Riot Data Dragon（ddragon.leagueoflegends.com） | 英雄、裝備的名稱與圖示 | Riot 官方公開資料 |
| CommunityDragon（raw.communitydragon.org） | 海克斯名稱（繁中／簡中）、稀有度、圖示、大亂鬥海克斯清單 | 社群維護的遊戲檔案鏡像 |
| arammayhem.com 資料下載（/data/v1） | 英雄與海克斯的選取率、英雄×海克斯組合 | CC BY 4.0（須註明「Data: arammayhem.com」） |

刻意不收錄任何勝率：Riot 開發者政策禁止顯示海克斯勝率（所有網站、應用程式與浮層）。
每 6 小時檢查一次：Data Dragon 版本或 arammayhem 發布版本有變才重新下載。
"""
from __future__ import annotations

import json
import logging
import re
import shutil
import threading
import time
from pathlib import Path

import requests

from .paths import DATA, ICONS

log = logging.getLogger("data")
CHECK_EVERY = 6 * 3600
SCHEMA = 3            # 資料格式版本：加了欄位（例如海克斯說明）就加 1，已下載的資料會自動重建
DD = "https://ddragon.leagueoflegends.com"
CD = "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global"
AM = "https://arammayhem.com/data/v1"
UA = {"User-Agent": "Prism (ARAM Mayhem helper; open-source)"}
RARITY = {"kSilver": (0, "silver"), "kGold": (1, "gold"), "kPrismatic": (2, "prismatic")}
ATTRIBUTION = [
    {"name": "arammayhem.com", "what": "選取率、英雄×海克斯組合", "license": "CC BY 4.0",
     "url": "https://arammayhem.com/data/"},
    {"name": "Riot Data Dragon", "what": "英雄、裝備名稱與圖示", "license": "Riot Games",
     "url": "https://developer.riotgames.com/docs/lol#data-dragon"},
    {"name": "CommunityDragon", "what": "海克斯名稱、稀有度與圖示", "license": "社群鏡像",
     "url": "https://www.communitydragon.org/"},
]


def _get(url: str):
    r = requests.get(url, timeout=30, headers=UA)
    r.raise_for_status()
    return r


def _cd_asset(path: str) -> str | None:
    """/lol-game-data/assets/ASSETS/UX/... → CommunityDragon 圖檔網址（路徑一律小寫）。"""
    if not path:
        return None
    return f"{CD}/default/" + path.replace("/lol-game-data/assets/", "").lower()


def _norm_key(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower().replace("aram_", ""))


ST = "https://raw.communitydragon.org/latest/game/zh_tw/data/menu/en_us/lol.stringtable.json"


def augment_texts(augs: list[dict]) -> dict[int, str]:
    """海克斯效果說明（繁中）：CommunityDragon 的遊戲字串表（約 30 MB，只在資料改版時下載一次、只留需要的幾句）。
    大亂鬥海克斯的字串鍵名不一致（kiwi_augment_x、kiwi_aram_x 只有名稱、說明借用 cherry_x），所以用名稱反查再試幾種前綴。
    數值寫在遊戲公式裡（@Stacks_Max@），字串表裡沒有，顯示成「？」。"""
    try:
        e = _get(ST).json().get("entries", {})
    except Exception as ex:
        log.warning("海克斯說明下載失敗：%s", ex)
        return {}
    by_name: dict[str, list[str]] = {}
    for k, v in e.items():
        if k.endswith("_name"):
            by_name.setdefault(v.strip(), []).append(k[:-5])
    out = {}
    for a in augs:
        base = re.sub(r"^(aram_|kiwi_)", "", a["augmentNameId"].lower())
        cands = []
        for p in by_name.get(a["nameTRA"].strip(), []):
            s = re.sub(r"^kiwi_(aram_|augment_)?", "", p)
            cands += [p, "kiwi_augment_" + s, "cherry_" + s, "kiwi_" + s]
        cands += ["kiwi_augment_" + base, "cherry_" + base, "kiwi_aram_" + base, "kiwi_" + base]
        for p in cands:
            t = next((e[p + suf] for suf in ("_summary", "_desc", "_tooltip") if (e.get(p + suf) or "").strip()), None)
            if t:
                t = re.sub(r"%i:\w+%", "", t)                 # 圖示標記（%i:scaleCrit%）
                out[a["id"]] = re.sub(r"@[^@]{1,40}@", "？", t)
                break
    return out


def remote_key() -> tuple[str, str, str]:
    """(Data Dragon 版本, arammayhem 發布編號, arammayhem 版本)；用來判斷要不要更新。"""
    dd = _get(f"{DD}/api/versions.json").json()[0]
    idx = _get(f"{AM}/index.json").json()
    return dd, str(idx.get("releaseId", "")), str(idx.get("latestPatch", ""))


def build(dest: Path, dd: str, am_release: str, am_patch: str) -> None:
    """下載三個來源，整理成稜鏡內部格式，寫到 dest。"""
    dest.mkdir(parents=True, exist_ok=True)
    w = lambda name, obj: (dest / name).write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")

    # --- 英雄、裝備（Data Dragon 繁中）
    champs_dd = _get(f"{DD}/cdn/{dd}/data/zh_TW/champion.json").json()["data"]
    items_dd = _get(f"{DD}/cdn/{dd}/data/zh_TW/item.json").json()["data"]

    # --- 海克斯（CommunityDragon）：大亂鬥清單 × 繁中／簡中名稱
    lists = _get(f"{CD}/zh_tw/v1/augment-lists.json").json()
    kiwi = next(x["augmentList"] for x in lists if x.get("modeName") == "KIWI")
    kiwi_keys = {p.rsplit("/", 1)[1] for p in kiwi}
    tw = [a for a in _get(f"{CD}/zh_tw/v1/cherry-augments.json").json()
          if a.get("augmentNameId") in kiwi_keys and a.get("nameTRA", "").strip()]
    cn = {a["id"]: a for a in _get(f"{CD}/zh_cn/v1/cherry-augments.json").json()}
    ids = {a["id"] for a in tw}

    # --- 選取率與組合（arammayhem，CC BY 4.0）
    am_aug = _get(f"{AM}/latest/augments.json").json()["rows"]
    am_champ = _get(f"{AM}/latest/champions.json").json()["rows"]
    am_combo = _get(f"{AM}/latest/combos.json").json()["rows"]
    by_tw = {a["nameTRA"]: a["id"] for a in tw}
    by_key = {_norm_key(a["augmentNameId"]): a["id"] for a in tw}
    slug2id = {}
    for r in am_aug:
        aid = by_tw.get((r.get("name") or {}).get("zh-TW")) or by_key.get(_norm_key(r["augmentId"]))
        if aid:
            slug2id[r["augmentId"]] = aid
    unmapped = [r["augmentId"] for r in am_aug if r["augmentId"] not in slug2id]
    if unmapped:
        log.warning("arammayhem 有 %d 個海克斯對不到遊戲 ID：%s", len(unmapped), ", ".join(unmapped[:8]))
    am_by_id = {slug2id[r["augmentId"]]: r for r in am_aug if r["augmentId"] in slug2id}

    texts = augment_texts(tw)
    augments = []
    for a in tw:
        rnum, rname = RARITY.get(a.get("rarity"), (0, "silver"))
        s = am_by_id.get(a["id"]) or {}
        augments.append({
            "id": a["id"], "name": a["nameTRA"].strip(), "key": a["augmentNameId"],
            "rarity": rnum, "rarityName": rname,
            "iconUrl": _cd_asset(a.get("augmentLargeIconPath") or a.get("augmentSmallIconPath")),
            "description": texts.get(a["id"], ""), "url": (am_by_id.get(a["id"]) or {}).get("url"),
            "stats": {"pickRate": s.get("pickRate"), "pickRateRank": s.get("pickRateRank"),
                      "pickRateChange": s.get("pickRateChange")},
        })
    # 同稀有度內的選取率名次（介面顯示「黃金第 3 名」）
    for rn in ("silver", "gold", "prismatic"):
        pool = sorted((a for a in augments if a["rarityName"] == rn and a["stats"]["pickRate"] is not None),
                      key=lambda a: -a["stats"]["pickRate"])
        for i, a in enumerate(pool, 1):
            a["stats"]["rarityRank"], a["stats"]["rarityTotal"] = i, len(pool)

    am_c = {r["championId"].lower(): r for r in am_champ}
    champions = []
    for c in champs_dd.values():
        s = am_c.get(c["id"].lower()) or {}
        champions.append({
            "id": int(c["key"]), "alias": c["id"], "name": c["name"], "title": c["title"],
            "iconUrl": f"{DD}/cdn/{dd}/img/champion/{c['image']['full']}",
            "stats": {"pickRate": s.get("pickRate"), "pickRateRank": s.get("pickRateRank")},
        })
    alias2cid = {c["alias"].lower(): c["id"] for c in champions}

    items = [{"id": int(k), "name": v["name"], "priceTotal": v.get("gold", {}).get("total", 0),
              "iconUrl": f"{DD}/cdn/{dd}/img/item/{k}.png"} for k, v in items_dd.items()]

    combos: dict[int, list] = {}
    for r in am_combo:
        cid = alias2cid.get(r["championId"].lower())
        augs = [slug2id.get(s) for s in r.get("augmentIds", [])]
        if not cid or not augs or None in augs:
            continue
        combos.setdefault(cid, []).append({"augs": augs, "types": r.get("types", []), "url": r.get("url")})

    meta = {"ddragon": dd, "arammayhem": am_release, "amPatch": am_patch,
            "gamePatch": ".".join(dd.split(".")[:2]), "attribution": ATTRIBUTION,
            "builtAt": time.strftime("%Y-%m-%d %H:%M")}
    w("meta.json", meta)
    w("augments.json", {"gamePatch": meta["gamePatch"], "data": augments})
    w("augments.zh-CN.json", {"data": [{"id": i, "name": cn[i]["nameTRA"].strip(), "rarity": a["rarity"]}
                                        for a in augments for i in [a["id"]] if i in cn and cn[i].get("nameTRA", "").strip()]})
    w("champions.json", {"data": champions})
    w("items.json", {"data": items})
    w("combos.json", {str(k): v for k, v in combos.items()})
    (dest / ".complete").write_text(meta["builtAt"])
    log.info("已下載資料：Data Dragon %s、arammayhem %s（%d 海克斯、%d 英雄、%d 位英雄有組合）",
             dd, am_patch, len(augments), len(champions), len(combos))


class Dataset:
    """目前使用中的資料。"""

    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.version = ""
        self.patch = ""
        self.meta: dict = {}
        self.augments: dict[int, dict] = {}
        self.champions: dict[int, dict] = {}
        self.by_alias: dict[str, dict] = {}
        self.items: dict[int, dict] = {}
        self.combos: dict[int, list] = {}
        self.updated_at = 0.0
        self.dir: Path | None = None

    # ---------------------------------------------------------- 下載
    def update(self, force: bool = False) -> bool:
        """有新版本就下載。回傳是否換了版本。"""
        try:
            dd, rel, am_patch = remote_key()
        except Exception as e:
            log.warning("資料更新檢查失敗：%s", e)
            return False
        name = f"{dd}+{re.sub(r'[^0-9A-Za-z]', '', rel)[-24:]}+s{SCHEMA}"
        dest = DATA / "open" / name
        if (dest / ".complete").exists() and not force:
            if self.dir != dest:
                (DATA / "current.txt").write_text("open/" + name)
                self.load()
                return True
            return False
        tmp = dest.with_name(name + ".tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        build(tmp, dd, rel, am_patch)
        shutil.rmtree(dest, ignore_errors=True)
        tmp.rename(dest)
        (DATA / "current.txt").write_text("open/" + name)
        self.load()
        for old in (DATA / "open").iterdir():          # 舊版本的資料用不到了
            if old.is_dir() and old != dest:
                shutil.rmtree(old, ignore_errors=True)
        threading.Thread(target=self.fetch_icons, daemon=True).start()
        return True

    def fetch_icons(self) -> None:
        """下載海克斯圖示（HUD 圖示比對用），已有的跳過。"""
        n = 0
        for a in list(self.augments.values()):
            p = ICONS / f"{a['id']}.png"
            if p.exists() or not a.get("iconUrl"):
                continue
            try:
                p.write_bytes(_get(a["iconUrl"]).content)
                n += 1
            except Exception:
                pass
        if n:
            log.info("下載了 %d 個海克斯圖示", n)

    # ---------------------------------------------------------- 讀取
    def load(self) -> bool:
        cur = (DATA / "current.txt").read_text().strip() if (DATA / "current.txt").exists() else ""
        base = DATA / cur
        if not cur.startswith("open/") or not (base / ".complete").exists():
            return False
        rd = lambda p: json.loads((base / p).read_text(encoding="utf-8"))
        with self.lock:
            self.meta = rd("meta.json")
            self.dir = base
            self.version = f"{self.meta['ddragon']}・{self.meta['amPatch']}"
            self.patch = self.meta["gamePatch"]
            self.augments = {a["id"]: a for a in rd("augments.json")["data"]}
            self.champions = {c["id"]: c for c in rd("champions.json")["data"]}
            self.by_alias = {c["alias"].lower(): c for c in self.champions.values()}
            self.items = {int(i["id"]): i for i in rd("items.json")["data"]}
            self.combos = {int(k): v for k, v in rd("combos.json").items()}
            self.updated_at = (base / ".complete").stat().st_mtime
        log.info("使用資料 %s（%d 海克斯、%d 英雄）", self.version, len(self.augments), len(self.champions))
        return True

    def augment_name_files(self) -> list[Path]:
        if not self.dir:
            return []
        return [p for p in (self.dir / "augments.json", self.dir / "augments.zh-CN.json") if p.exists()]

    def champion_combos(self, cid: int) -> list[dict]:
        return self.combos.get(cid, [])

    def champion_by_alias(self, alias: str) -> dict | None:
        return self.by_alias.get((alias or "").lower())

    def item(self, iid: int) -> dict:
        return self.items.get(int(iid), {})


DATASET = Dataset()


def start_updater() -> None:
    def loop():
        while True:
            try:
                DATASET.update()
            except Exception:
                log.exception("資料更新失敗")
            time.sleep(CHECK_EVERY)
    threading.Thread(target=loop, daemon=True, name="data-updater").start()
