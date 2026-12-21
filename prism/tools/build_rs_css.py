"""產生 ui/rs.css：「其他玩家的近期戰績」卡片，每個風格各一套設計（不只是換顏色）。

卡片出現在：載入畫面每個人的卡片上（overlay.html）、客戶端選角每一列／組隊房間每面旗幟（client.html），
主視窗名單（main.html 的 .rs-row）只吃數字、勝敗格子、連勝標籤的造型。

結構（common.js 的 Prism.rsCard）：
  .rs-card > s.rs-fx(i,i)   裝飾層（框線、角標、紋路…，不接收滑鼠）
           > .rs-who        名字（房間）
           > .rs-top > .rs-big(.rs-lab 勝率 + .rs-wr 數字) + .rs-rec(勝敗) + .rs-tag(連勝／連敗)
           > .rs-dots > i.rs-w / i.rs-l   最近 10 場
           > .rs-ft         KDA、這隻英雄的紀錄
寫法：«12» 會換成 calc(var(--u)*12)（--u ＝ 2560x1600 畫面的 1px）；@ 換成 [data-dir=<id>]。
客戶端浮層會一直顯示，所以這裡全部是靜態造型，不放無限動畫。改完執行：python tools/build_rs_css.py
"""
import re
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "ui" / "rs.css"


def corners(color: str, length: str, thick: str) -> str:
    """四角 L 形角標（背景漸層畫）"""
    g = f"linear-gradient({color},{color})"
    parts = []
    for pos in ("0 0", "100% 0", "0 100%", "100% 100%"):
        parts += [f"{g} {pos}/{length} {thick}", f"{g} {pos}/{thick} {length}"]
    return "background:" + ",".join(parts) + ";background-repeat:no-repeat"


HEAD = r"""/* 由 tools/build_rs_css.py 產生，不要直接改這個檔
   其他玩家的近期戰績卡片：每個風格各自的框、數字字型、勝率標籤、最近 10 場的格子形狀、連勝標籤。 */
.rs-fx{position:absolute;inset:0;pointer-events:none;z-index:0;overflow:hidden;border-radius:inherit}
.rs-fx i{position:absolute;display:block}
.rs-card>:not(.rs-fx){position:relative;z-index:1}
.rs-big{display:flex;flex-direction:column;align-items:flex-start;flex:none}
.rs-lab{font-size:«13»;line-height:1;letter-spacing:.14em;color:var(--mute);margin-bottom:«3»;white-space:nowrap}
.rs-row .rs-lab{display:none}
.rs-rec>div span{margin:0 .3em 0 .12em;color:var(--mute);font-size:.9em}
.rs-tag em,.rs-ft em{font-style:normal}
.rs-tag em{margin-left:.12em}
.rs-ft em{color:var(--mute)}
.rs-who{font-weight:700}
/* 客戶端選角／房間的卡片比較窄：連勝標籤放到右下角（那一行右邊是空的），不壓到勝敗數字 */
.rs-card.rs-cs .rs-top{position:static}
.rs-card.rs-cs .rs-top>*{position:relative;z-index:1}
.rs-card.rs-cs .rs-tag{position:absolute;top:auto;right:«10»;bottom:«9»;margin:0;z-index:2}
"""

T = {}

# ================================================================ 紅黑白・打擊感
T["p5r"] = r"""/* P5 皇家版：斜切紅黑剪報卡、白字黑邊大數字、勒索信拼貼字、亂角度方塊 */
@ .rs-card{background:#0b0b0b;border:0;border-radius:0;clip-path:polygon(0 «6»,100% 0,calc(100% - «8») 100%,«4» calc(100% - «4»));box-shadow:none;backdrop-filter:none}
@ .rs-card.rs-me{background:#e60012}
@ .rs-fx i:nth-child(1){right:«-30»;top:«-20»;width:«120»;height:«60»;background:#e60012;transform:rotate(-18deg)}
@ .rs-card.rs-me .rs-fx i:nth-child(1){background:#0b0b0b}
@ .rs-fx i:nth-child(2){left:0;right:0;bottom:«10»;height:«3»;background:#fff;transform:rotate(-1.2deg);opacity:.85}
@ .rs-wr{font-family:"Anton",var(--font-num);font-style:italic;font-size:«54»;color:#fff;-webkit-text-stroke:«2» #000;
  text-shadow:«4» «4» 0 #e60012;transform:rotate(-5deg);letter-spacing:.02em}
@ .rs-card.rs-me .rs-wr{text-shadow:«4» «4» 0 #000}
@ .rs-wr.rs-lo{color:#bdbdbd}
@ .rs-lab{font-family:"Dela Gothic One",var(--font-disp);letter-spacing:0;font-size:«15»;background:#e60012;color:#fff;padding:«1» «5»;transform:rotate(-4deg)}
@ .rs-card.rs-me .rs-lab{background:#fff;color:#000}
@ .rs-rec{color:#fff}
@ .rs-rec small{color:#e9e9e9}
@ .rs-dots{gap:«5»}
@ .rs-dots i{border-radius:0;background:#fff}
@ .rs-dots i.rs-l{background:#e60012;opacity:1}
@ .rs-card.rs-me .rs-dots i.rs-l{background:#000}
@ .rs-card .rs-dots i{height:«14»;max-width:«22»}
@ .rs-dots i:nth-child(odd){transform:rotate(9deg)}
@ .rs-dots i:nth-child(even){transform:rotate(-7deg) scale(.86)}
@ .rs-tag{border-radius:0;font-family:"Dela Gothic One",var(--font-disp);transform:rotate(6deg);box-shadow:none}
@ .rs-tag.rs-up{background:#fff;color:#000}
@ .rs-tag.rs-down{background:#000;color:#fff;outline:«2» solid #fff}
@ .rs-ft{color:#ddd}
@ .rs-ft b{color:#fff}
@ .rs-big{margin-right:«10»}
@ .rs-who{background:#fff;color:#000;font-family:var(--font-body);font-weight:900;padding:0 «8»;transform:skewX(-12deg);width:max-content;max-width:100%}
"""

T["p5x"] = r"""/* P5X 夜幕魅影：白色預告信卡、左上紅色色塊、紅黑菱形、細黑線 */
@ .rs-card{background:#fff;color:#111;border:0;border-radius:0;box-shadow:«6» «6» 0 rgba(0,0,0,.55);backdrop-filter:none}
@ .rs-card.rs-me{box-shadow:«6» «6» 0 #e50012}
@ .rs-fx i:nth-child(1){left:0;top:0;width:«64»;height:«64»;background:#e50012;clip-path:polygon(0 0,100% 0,0 100%)}
@ .rs-fx i:nth-child(2){left:«10»;right:«10»;bottom:«8»;height:«2»;background:#111}
@ .rs-wr{font-family:"Montserrat",var(--font-num);font-weight:900;font-size:«48»;color:#111;letter-spacing:-.02em}
@ .rs-wr.rs-hi{color:#e50012}
@ .rs-wr.rs-lo{color:#777}
@ .rs-lab{color:#fff;background:#111;padding:«2» «6»;font-weight:900;letter-spacing:.2em}
@ .rs-rec,.rs-ft b{color:#111}
@ .rs-rec small,.rs-ft,.rs-rec>div span,.rs-ft em{color:#666}
@ .rs-dots{gap:«6»}
@ .rs-dots i{clip-path:var(--tm-diamond,polygon(50% 0,100% 50%,50% 100%,0 50%));border-radius:0;background:#e50012}
@ .rs-dots i.rs-l{background:#111;opacity:1}
@ .rs-card .rs-dots i{flex:none;width:«16»;height:«16»}
@ .rs-tag{border-radius:0;clip-path:polygon(«8» 0,100% 0,calc(100% - «8») 100%,0 100%);padding:«2» «14»;box-shadow:none}
@ .rs-tag.rs-up{background:#e50012;color:#fff}
@ .rs-tag.rs-down{background:#111;color:#fff}
@ .rs-who{color:#e50012;font-weight:900;letter-spacing:.04em;padding-left:«40»}
@ .rs-msg{color:#555}
"""

T["strinova"] = r"""/* 卡拉彼丘：明亮白底戰術貼條、深灰角標、紅白警示膠帶的連勝、膠帶段的勝敗 */
@ .rs-card{background:#eceef1;color:#2b2d33;border:0;border-radius:«3»;box-shadow:0 «4» «14» rgba(0,0,0,.35);backdrop-filter:none}
@ .rs-card.rs-me{box-shadow:0 0 0 «3» #ef3a4c,0 «4» «14» rgba(0,0,0,.35)}
@ .rs-fx{CORNERS_STRINOVA}
@ .rs-fx i:nth-child(1){right:«10»;top:«10»;width:«16»;height:«16»;background:#ef3a4c;clip-path:polygon(40% 0,60% 0,60% 40%,100% 40%,100% 60%,60% 60%,60% 100%,40% 100%,40% 60%,0 60%,0 40%,40% 40%)}
@ .rs-wr{font-family:var(--font-num);font-weight:800;font-size:«46»;color:#2b2d33}
@ .rs-wr.rs-hi{color:#ef3a4c}
@ .rs-lab{background:#2b2d33;color:#eceef1;padding:«2» «6»;letter-spacing:.18em;font-weight:700}
@ .rs-rec,.rs-ft b{color:#2b2d33}
@ .rs-rec small,.rs-ft,.rs-rec>div span,.rs-ft em{color:#6b6f78}
@ .rs-dots{gap:«3»}
@ .rs-dots i{border-radius:0;background:#2b2d33;transform:skewX(-20deg)}
@ .rs-dots i.rs-l{background:transparent;box-shadow:inset 0 0 0 «2» #9aa0aa;opacity:1}
@ .rs-card .rs-dots i{height:«10»}
@ .rs-tag{border-radius:0;color:#2b2d33;font-weight:900;box-shadow:none;padding:«2» «10»}
@ .rs-tag.rs-up{background:repeating-linear-gradient(-45deg,#ef3a4c 0 «8»,#fff 0 «16»);color:#fff;text-shadow:0 0 «3» #000,0 0 «3» #000}
@ .rs-tag.rs-down{background:repeating-linear-gradient(-45deg,#2b2d33 0 «8»,#9aa0aa 0 «16»);color:#fff;text-shadow:0 0 «3» #000}
@ .rs-who{color:#2b2d33;border-left:«5» solid #ef3a4c;padding-left:«8»}
@ .rs-msg{color:#6b6f78}
"""

T["pgr"] = r"""/* 戰雙帕彌什：黑灰機械框、紅色警示切角、SYS 標籤、上下三角勝敗 */
@ .rs-card{background:linear-gradient(#1c1d21,#121316);color:#e9e9e9;border:0;border-radius:0;
  clip-path:polygon(«14» 0,100% 0,100% calc(100% - «14»),calc(100% - «14») 100%,0 100%,0 «14»);box-shadow:none}
@ .rs-fx i:nth-child(1){left:0;top:0;width:«40»;height:«4»;background:#d7263d;box-shadow:0 0 «10» #d7263d}
@ .rs-fx i:nth-child(2){left:0;right:0;top:0;bottom:0;background:repeating-linear-gradient(transparent 0 «3»,rgba(255,255,255,.03) «3» «4»)}
@ .rs-card.rs-me .rs-fx i:nth-child(2){box-shadow:inset 0 0 0 «2» #d7263d,inset 0 0 «24» rgba(215,38,61,.35)}
@ .rs-wr{font-family:"Oswald",var(--font-num);font-size:«48»;font-weight:600;color:#e9e9e9;text-shadow:0 0 «8» rgba(215,38,61,.55)}
@ .rs-wr.rs-hi{color:#ff4d62}
@ .rs-lab{color:#d7263d;font-family:"Oswald",var(--font-num);letter-spacing:.22em}
@ .rs-lab::before{content:"SYS//"}
@ .rs-dots{gap:«5»}
@ .rs-dots i{border-radius:0;background:#ff4d62;clip-path:polygon(50% 0,100% 100%,0 100%)}
@ .rs-dots i.rs-l{background:#6d6f76;clip-path:polygon(0 0,100% 0,50% 100%);opacity:1}
@ .rs-card .rs-dots i{flex:none;width:«16»;height:«14»}
@ .rs-tag{border-radius:0;font-family:"Oswald",var(--font-num);letter-spacing:.1em;box-shadow:none;
  clip-path:polygon(«6» 0,100% 0,100% calc(100% - «6»),calc(100% - «6») 100%,0 100%,0 «6»)}
@ .rs-tag.rs-up{background:#d7263d;color:#16171a}
@ .rs-tag.rs-up::before{content:"▲ "}
@ .rs-tag.rs-down{background:#3a3c42;color:#e9e9e9}
@ .rs-tag.rs-down::before{content:"▼ "}
@ .rs-who{font-family:"Oswald",var(--font-num);letter-spacing:.06em;color:#e9e9e9;border-bottom:«1» solid #d7263d;padding-bottom:«2»}
"""

T["limbus"] = r"""/* 邊獄公司：鏽黑底、黃銅雙線框、襯線大數字、血紅斜標籤、黃銅鉚釘勝敗 */
@ .rs-card{background:#1c1410;color:#f1dcb0;border:«2» solid #8a6a35;border-radius:0;box-shadow:0 «6» «18» rgba(0,0,0,.6);backdrop-filter:none}
@ .rs-card.rs-me{border-color:#f0cf8a;box-shadow:0 0 «16» rgba(240,207,138,.45)}
@ .rs-fx i:nth-child(1){inset:«5»;border:«1» solid rgba(217,169,97,.55)}
@ .rs-fx i:nth-child(2){left:0;top:0;width:«36»;height:«36»;background:#a3241a;clip-path:polygon(0 0,100% 0,0 100%)}
@ .rs-wr{font-family:"Noto Serif TC",serif;font-weight:900;font-size:«48»;color:#d9a961}
@ .rs-wr.rs-hi{color:#f0cf8a}
@ .rs-wr.rs-lo{color:#b9572f}
@ .rs-lab{font-family:"Noto Serif TC",serif;color:#d9a961;letter-spacing:.3em}
@ .rs-lab::before{content:"— "}
@ .rs-rec small,.rs-ft,.rs-rec>div span,.rs-ft em{color:#a8916a}
@ .rs-ft b,.rs-rec{color:#f1dcb0}
@ .rs-dots{gap:«5»}
@ .rs-dots i{border-radius:50%;background:radial-gradient(circle at 35% 35%,#ffe3a6,#d9a961 50%,#6f5225)}
@ .rs-dots i.rs-l{background:#2a1e17;box-shadow:inset 0 0 0 «2» #a3241a;opacity:1}
@ .rs-card .rs-dots i{flex:none;width:«14»;height:«14»}
@ .rs-tag{border-radius:0;font-family:"Noto Serif TC",serif;transform:skewX(-14deg);box-shadow:none;border:«2» solid #d9a961}
@ .rs-tag.rs-up{background:#a3241a;color:#f1dcb0}
@ .rs-tag.rs-down{background:#2a1e17;color:#b9572f;border-color:#6f5225}
@ .rs-who{font-family:"Noto Serif TC",serif;color:#f0cf8a;padding-left:«30»}
"""

# ================================================================ 黑底亮色・工業
T["zzz"] = r"""/* 絕區零：黑底大圓角、螢光黃膠囊數字、青色貼紙標籤、黃黑斜紋底條、圓點勝敗 */
@ .rs-card{background:#0a0a0a;color:#f5f5f0;border:«3» solid #2a2a2a;border-radius:«22»;box-shadow:0 «6» «16» rgba(0,0,0,.6);backdrop-filter:none}
@ .rs-card.rs-me{border-color:#d2f000}
@ .rs-fx i:nth-child(1){left:0;right:0;bottom:0;height:«7»;background:repeating-linear-gradient(45deg,#d2f000 0 «8»,#0a0a0a 0 «16»)}
@ .rs-wr{font-family:var(--font-num);font-weight:900;font-size:«40»;background:#d2f000;color:#0a0a0a;border-radius:999px;padding:«2» «14»;font-style:italic}
@ .rs-wr.rs-lo{background:#3a3a3a;color:#f5f5f0}
@ .rs-row .rs-wr{padding:0 «10»}
@ .rs-lab{background:#22dcff;color:#0a0a0a;border-radius:999px;padding:«1» «8»;font-weight:900;transform:rotate(-6deg);margin-bottom:«5»}
@ .rs-dots{gap:«5»}
@ .rs-dots i{border-radius:50%;background:#d2f000}
@ .rs-dots i.rs-l{background:#333;box-shadow:inset 0 0 0 «2» #555;opacity:1}
@ .rs-card .rs-dots i{flex:none;width:«15»;height:«15»}
@ .rs-tag{border-radius:999px;border:«3» solid #0a0a0a;font-weight:900;transform:rotate(-5deg);box-shadow:none}
@ .rs-tag.rs-up{background:#d2f000;color:#0a0a0a}
@ .rs-tag.rs-up::after{content:"!!"}
@ .rs-tag.rs-down{background:#22dcff;color:#0a0a0a}
@ .rs-who{display:inline-block;background:#f5f5f0;color:#0a0a0a;border-radius:999px;padding:0 «12»;max-width:100%;width:max-content}
"""

T["endfield"] = r"""/* 終末地：淺灰工業面板、黃色刻度尺、十字準星角、細長刻度勝敗 */
@ .rs-card{background:#e5e5e0;color:#161616;border:«1» solid #161616;border-radius:0;box-shadow:0 «4» «14» rgba(0,0,0,.4);backdrop-filter:none}
@ .rs-card.rs-me{outline:«3» solid #ffe200;outline-offset:«-3»}
@ .rs-fx i:nth-child(1){left:0;right:0;top:0;height:«8»;background:repeating-linear-gradient(90deg,#161616 0 «1»,transparent «1» «10»),#ffe200}
@ .rs-fx i:nth-child(2){right:«8»;bottom:«8»;width:«18»;height:«18»;background:linear-gradient(#161616,#161616) 50% 0/«1» 100% no-repeat,linear-gradient(#161616,#161616) 0 50%/100% «1» no-repeat}
@ .rs-top{margin-top:«4»}
@ .rs-wr{font-family:"Barlow",var(--font-num);font-weight:700;font-size:«46»;color:#161616;box-shadow:inset 0 «-8» 0 #ffe200}
@ .rs-lab{color:#161616;font-family:"Barlow",var(--font-num);letter-spacing:.25em;font-size:«12»}
@ .rs-lab::before{content:"// "}
@ .rs-rec,.rs-ft b{color:#161616}
@ .rs-rec small,.rs-ft,.rs-rec>div span,.rs-ft em{color:#5e5e58}
@ .rs-dots{gap:«6»;align-items:flex-end}
@ .rs-dots i{border-radius:0;background:#161616}
@ .rs-dots i.rs-l{background:#b3b3ab;opacity:1}
@ .rs-card .rs-dots i{flex:none;width:«5»;height:«18»}
@ .rs-card .rs-dots i.rs-l{height:«9»}
@ .rs-tag{border-radius:0;background:#ffe200;color:#161616;box-shadow:inset 0 0 0 «1» #161616;font-family:"Barlow",var(--font-num);font-weight:700}
@ .rs-tag.rs-down{background:#161616;color:#ffe200}
@ .rs-who{color:#161616;font-family:"Barlow",var(--font-num);letter-spacing:.08em;border-left:«6» solid #ffe200;padding-left:«8»;margin-top:«6»}
@ .rs-msg{color:#5e5e58}
"""

T["ark"] = r"""/* 明日方舟：黑底白塊、藍色角標、PRTS 浮水印、方塊勝敗 */
@ .rs-card{background:#191919;color:#ececec;border:0;border-left:«6» solid #0098dc;border-radius:0;box-shadow:0 «4» «14» rgba(0,0,0,.5)}
@ .rs-card.rs-me{background:#232323;box-shadow:inset 0 0 0 «2» #ececec}
@ .rs-fx i:nth-child(1){right:0;top:0;width:«34»;height:«34»;background:#0098dc;clip-path:polygon(0 0,100% 0,100% 100%)}
@ .rs-fx i:nth-child(2){right:«10»;bottom:«-8»;font:900 «46»/1 "Rajdhani",var(--font-num);color:rgba(255,255,255,.05);letter-spacing:.05em}
@ .rs-fx i:nth-child(2)::before{content:"PRTS"}
@ .rs-wr{font-family:"Rajdhani",var(--font-num);font-weight:700;font-size:«44»;background:#ececec;color:#191919;padding:0 «8»}
@ .rs-wr.rs-hi{background:#0098dc;color:#fff}
@ .rs-lab{color:#0098dc;font-family:"Rajdhani",var(--font-num);font-weight:700;letter-spacing:.3em}
@ .rs-dots{gap:«4»}
@ .rs-dots i{border-radius:0;background:#ececec}
@ .rs-dots i.rs-l{background:#4a4a4a;opacity:1}
@ .rs-card .rs-dots i{height:«10»}
@ .rs-tag{border-radius:0;box-shadow:none;font-weight:700}
@ .rs-tag.rs-up{background:#ececec;color:#191919}
@ .rs-tag.rs-down{background:#000;color:#ececec;box-shadow:inset 0 0 0 «1» #555}
@ .rs-who{color:#ececec;font-weight:700;letter-spacing:.06em}
@ .rs-who::after{content:"";display:block;width:«28»;height:«3»;background:#0098dc;margin-top:«2»}
"""

T["gf2"] = r"""/* 少女前線2：軍規深灰切角、橙色角標、箭形勝敗、準星 */
@ .rs-card{background:#17181a;color:#e3e3df;border:0;border-radius:0;
  clip-path:polygon(0 0,calc(100% - «18») 0,100% «18»,100% 100%,«18» 100%,0 calc(100% - «18»));box-shadow:none}
@ .rs-fx{CORNERS_GF2}
@ .rs-card.rs-me .rs-fx{background-color:rgba(240,115,32,.12)}
@ .rs-fx i:nth-child(1){right:«12»;top:«22»;width:«22»;height:«22»;border-radius:50%;box-shadow:inset 0 0 0 «1» rgba(240,115,32,.7);
  background:linear-gradient(rgba(240,115,32,.7),rgba(240,115,32,.7)) 50% 0/«1» 100% no-repeat,linear-gradient(rgba(240,115,32,.7),rgba(240,115,32,.7)) 0 50%/100% «1» no-repeat}
@ .rs-wr{font-family:"Barlow Condensed",var(--font-num);font-weight:700;font-size:«50»;color:#e3e3df}
@ .rs-wr.rs-hi{color:#f07320}
@ .rs-lab{color:#f07320;font-family:"Barlow Condensed",var(--font-num);letter-spacing:.24em}
@ .rs-dots{gap:«2»}
@ .rs-dots i{border-radius:0;background:#f07320;clip-path:polygon(0 0,70% 0,100% 50%,70% 100%,0 100%,30% 50%)}
@ .rs-dots i.rs-l{background:#4b4d52;opacity:1}
@ .rs-card .rs-dots i{height:«14»}
@ .rs-tag{border-radius:0;box-shadow:none;font-family:"Barlow Condensed",var(--font-num);font-weight:700;letter-spacing:.08em;
  clip-path:polygon(0 0,calc(100% - «7») 0,100% «7»,100% 100%,«7» 100%,0 calc(100% - «7»))}
@ .rs-tag.rs-up{background:#f07320;color:#17181a}
@ .rs-tag.rs-down{background:#3a3c40;color:#e3e3df}
@ .rs-who{color:#e3e3df;font-family:"Barlow Condensed",var(--font-num);letter-spacing:.06em}
@ .rs-who::before{content:"▶ ";color:#f07320}
"""

T["nikke"] = r"""/* 妮姬：白卡藍表頭、科技細線、六角形勝敗 */
@ .rs-card{background:#f1f6fb;color:#08111e;border:0;border-radius:«4»;box-shadow:0 «6» «16» rgba(0,0,0,.45);padding-top:«30»;backdrop-filter:none}
@ .rs-card.rs-cs{padding-top:«26»}
@ .rs-card.rs-me{box-shadow:0 0 0 «3» #38c8ff,0 «6» «16» rgba(0,0,0,.45)}
@ .rs-fx i:nth-child(1){left:0;right:0;top:0;height:«20»;background:linear-gradient(90deg,#0d6fd1,#38c8ff)}
@ .rs-fx i:nth-child(2){left:«10»;top:«4»;font:700 «12»/«12» "Oswald",var(--font-num);color:#fff;letter-spacing:.3em}
@ .rs-fx i:nth-child(2)::before{content:"RECORD"}
@ .rs-wr{font-family:"Barlow Condensed",var(--font-num);font-weight:700;font-size:«46»;color:#0d6fd1}
@ .rs-wr.rs-lo{color:#6b7a8c}
@ .rs-lab{color:#0d6fd1;letter-spacing:.2em;font-weight:700}
@ .rs-rec,.rs-ft b{color:#08111e}
@ .rs-rec small,.rs-ft,.rs-rec>div span,.rs-ft em{color:#5f6f82}
@ .rs-dots{gap:«3»}
@ .rs-dots i{border-radius:0;background:#38c8ff;clip-path:polygon(25% 5%,75% 5%,100% 50%,75% 95%,25% 95%,0 50%)}
@ .rs-dots i.rs-l{background:#c7d2de;opacity:1}
@ .rs-card .rs-dots i{flex:none;width:«17»;height:«15»}
@ .rs-tag{border-radius:«3»;box-shadow:none;overflow:hidden;background:#fff;color:#08111e;border:«1» solid #0d6fd1;border-top:«5» solid #0d6fd1}
@ .rs-tag.rs-down{border-color:#6b7a8c;color:#6b7a8c}
@ .rs-who{color:#08111e;font-weight:800}
@ .rs-lb .rs-fx i:nth-child(2)::before{content:"SQUAD"}
@ .rs-msg{color:#5f6f82}
"""

T["snow"] = r"""/* 塵白禁區：灰白科技、亮藍斜切角、平行四邊形勝敗 */
@ .rs-card{background:#edf1f5;color:#2a2e36;border:0;border-radius:0;clip-path:polygon(0 0,100% 0,100% calc(100% - «20»),calc(100% - «20») 100%,0 100%);box-shadow:none;backdrop-filter:none}
@ .rs-fx i:nth-child(1){right:0;bottom:0;width:«20»;height:«20»;background:#2f7dff;clip-path:polygon(100% 0,100% 100%,0 100%)}
@ .rs-fx i:nth-child(2){left:0;top:0;bottom:0;width:«4»;background:#2f7dff}
@ .rs-card.rs-me .rs-fx i:nth-child(2){width:«10»}
@ .rs-wr{font-family:"Titillium Web",var(--font-num);font-weight:700;font-size:«46»;color:#2a2e36;font-style:italic}
@ .rs-wr.rs-hi{color:#2f7dff}
@ .rs-lab{color:#fff;background:#2f7dff;padding:«1» «10» «1» «6»;clip-path:polygon(0 0,100% 0,calc(100% - «6») 100%,0 100%);letter-spacing:.16em}
@ .rs-rec,.rs-ft b{color:#2a2e36}
@ .rs-rec small,.rs-ft,.rs-rec>div span,.rs-ft em{color:#6c7480}
@ .rs-dots{gap:«2»}
@ .rs-dots i{border-radius:0;background:#2f7dff;transform:skewX(-28deg)}
@ .rs-dots i.rs-l{background:#c3cad3;opacity:1}
@ .rs-card .rs-dots i{height:«11»}
@ .rs-tag{border-radius:0;transform:skewX(-18deg);box-shadow:none}
@ .rs-tag.rs-up{background:#2f7dff;color:#fff}
@ .rs-tag.rs-down{background:#2a2e36;color:#edf1f5}
@ .rs-who{color:#2a2e36;font-weight:700;font-style:italic}
@ .rs-msg{color:#6c7480}
"""

# ================================================================ 柔和・奇幻
T["ww"] = r"""/* 鳴潮：深色玻璃、細金雙線、頂端菱形、菱形勝敗（輸＝空心） */
@ .rs-card{background:linear-gradient(160deg,rgba(18,22,30,.92),rgba(10,12,18,.92));color:#ece8dc;border:«1» solid rgba(216,195,137,.55);border-radius:«2»}
@ .rs-card.rs-me{border-color:#d8c389;box-shadow:0 0 «18» rgba(216,195,137,.35)}
@ .rs-fx i:nth-child(1){inset:«4»;border:«1» solid rgba(216,195,137,.25)}
@ .rs-fx i:nth-child(2){left:50%;top:«-1»;width:«12»;height:«12»;background:#d8c389;transform:translate(-50%,-50%) rotate(45deg)}
@ .rs-wr{font-family:var(--font-num);font-weight:300;font-size:«50»;color:#ece8dc;letter-spacing:.02em}
@ .rs-wr.rs-hi{color:#f0dca0}
@ .rs-lab{color:#d8c389;letter-spacing:.4em;font-size:«12»}
@ .rs-lab::before{content:"◆ ";font-size:.8em}
@ .rs-dots{gap:«7»}
@ .rs-dots i{border-radius:0;background:#d8c389;transform:rotate(45deg) scale(.75)}
@ .rs-dots i.rs-l{background:transparent;box-shadow:inset 0 0 0 «2» rgba(216,195,137,.5);opacity:1}
@ .rs-card .rs-dots i{flex:none;width:«14»;height:«14»}
@ .rs-tag{border-radius:0;background:transparent;box-shadow:none;border-top:«1» solid;border-bottom:«1» solid;letter-spacing:.2em}
@ .rs-tag.rs-up{color:#f0dca0}
@ .rs-tag.rs-down{color:#9aa0ad}
@ .rs-who{color:#ece8dc;letter-spacing:.12em;font-weight:500;text-align:center}
"""

T["hsr"] = r"""/* 星穹鐵道：星空深藍、金色軌道弧線、四芒星勝敗、白色膠囊連勝 */
@ .rs-card{background:radial-gradient(120% 90% at 100% 0,#1d2245,#0b0d19 70%);color:#f1efe8;border:«1» solid rgba(226,194,126,.4);border-radius:«14»}
@ .rs-card.rs-me{border-color:#e2c27e;box-shadow:0 0 «16» rgba(226,194,126,.4)}
@ .rs-fx i:nth-child(1){right:«-60»;top:«-70»;width:«170»;height:«170»;border-radius:50%;border:«1» solid rgba(226,194,126,.45)}
@ .rs-fx i:nth-child(2){right:«20»;top:«12»;width:«14»;height:«14»;background:#f6e2b0;clip-path:polygon(50% 0,61% 39%,100% 50%,61% 61%,50% 100%,39% 61%,0 50%,39% 39%)}
@ .rs-wr{font-family:"Outfit",var(--font-num);font-weight:600;font-size:«46»;color:#e2c27e}
@ .rs-wr.rs-lo{color:#a9aec8}
@ .rs-lab{color:#c9b98f;letter-spacing:.3em}
@ .rs-dots{gap:«4»}
@ .rs-dots i{border-radius:0;background:#f6e2b0;clip-path:polygon(50% 0,61% 39%,100% 50%,61% 61%,50% 100%,39% 61%,0 50%,39% 39%)}
@ .rs-dots i.rs-l{background:#3b4166;opacity:1}
@ .rs-card .rs-dots i{flex:none;width:«18»;height:«18»}
@ .rs-tag{border-radius:999px;box-shadow:none;font-weight:700}
@ .rs-tag.rs-up{background:#f1efe8;color:#0b0d19}
@ .rs-tag.rs-down{background:#2a2f52;color:#c4c8e0}
@ .rs-who{color:#f1efe8;font-weight:600}
"""

T["ba"] = r"""/* 蔚藍檔案：白卡藍斜面、右上黃色光環、三角網格、三角勝敗、斜面按鈕連勝 */
@ .rs-card{background:linear-gradient(135deg,#fff 70%,#e3f1ff);color:#1f3657;border:0;border-radius:«8»;box-shadow:0 «6» «16» rgba(18,140,251,.35);backdrop-filter:none}
@ .rs-card.rs-me{box-shadow:0 0 0 «3» #128cfb,0 «6» «16» rgba(18,140,251,.35)}
@ .rs-fx i:nth-child(1){right:«14»;top:«6»;width:«40»;height:«14»;border-radius:50%;border:«3» solid #ffd23f;box-shadow:0 0 «8» rgba(255,210,63,.7)}
@ .rs-fx i:nth-child(2){left:0;right:0;bottom:0;height:45%;opacity:.35;
  background:linear-gradient(60deg,transparent 48%,#9fd0ff 49% 51%,transparent 52%) 0 0/«24» «42»,linear-gradient(-60deg,transparent 48%,#9fd0ff 49% 51%,transparent 52%) 0 0/«24» «42»}
@ .rs-wr{font-family:"Rubik",var(--font-num);font-weight:800;font-size:«46»;color:#128cfb;font-style:italic}
@ .rs-wr.rs-lo{color:#7b8aa3}
@ .rs-lab{color:#fff;background:#128cfb;border-radius:«4»;padding:«2» «8»;transform:skewX(-12deg);font-weight:700}
@ .rs-rec,.rs-ft b{color:#1f3657}
@ .rs-rec small,.rs-ft,.rs-rec>div span,.rs-ft em{color:#5d7090}
@ .rs-dots{gap:«4»}
@ .rs-dots i{border-radius:0;background:#128cfb;clip-path:polygon(50% 0,100% 100%,0 100%)}
@ .rs-dots i:nth-child(even){transform:rotate(180deg)}
@ .rs-dots i.rs-l{background:#ffb5c6;opacity:1}
@ .rs-card .rs-dots i{flex:none;width:«16»;height:«14»}
@ .rs-tag{border-radius:«5»;transform:skewX(-12deg);box-shadow:0 «3» 0 rgba(0,0,0,.18);font-weight:800}
@ .rs-tag.rs-up{background:#ffd23f;color:#1f3657}
@ .rs-tag.rs-down{background:#1f3657;color:#fff}
@ .rs-who{color:#1f3657;font-weight:800}
@ .rs-msg{color:#5d7090}
"""

T["r1999"] = r"""/* 重返未來：1999：舊紙票根（兩側齒孔）、褐墨襯線數字、郵戳圈、橡皮章連勝 */
@ .rs-card{background:#ebe1cc;color:#3b2a1e;border:0;border-radius:«3»;box-shadow:0 «5» «14» rgba(0,0,0,.45);backdrop-filter:none;
  -webkit-mask:radial-gradient(circle «5» at 0 50%,#0000 98%,#000) 0 0/51% «16» repeat-y,radial-gradient(circle «5» at 100% 50%,#0000 98%,#000) 100% 0/51% «16» repeat-y;
  mask:radial-gradient(circle «5» at 0 50%,#0000 98%,#000) 0 0/51% «16» repeat-y,radial-gradient(circle «5» at 100% 50%,#0000 98%,#000) 100% 0/51% «16» repeat-y}
@ .rs-card.rs-me{background:#f3e3bf}
@ .rs-fx i:nth-child(1){inset:«6» «12»;border:«1» dashed rgba(59,42,30,.35)}
@ .rs-fx i:nth-child(2){right:«14»;bottom:«8»;width:«52»;height:«52»;border-radius:50%;border:«2» solid rgba(196,88,42,.35);transform:rotate(-14deg)}
@ .rs-fx i:nth-child(2)::before{content:"1999";position:absolute;inset:0;display:grid;place-items:center;font:700 «13»/1 "Playfair Display",serif;color:rgba(196,88,42,.4)}
@ .rs-wr{font-family:"Playfair Display",var(--font-num);font-weight:700;font-size:«48»;color:#3b2a1e;font-style:italic}
@ .rs-wr.rs-hi{color:#c4582a}
@ .rs-lab{font-family:"Cactus Classical Serif",serif;color:#7a5a3e;letter-spacing:.3em}
@ .rs-rec,.rs-ft b{color:#3b2a1e}
@ .rs-rec small,.rs-ft,.rs-rec>div span,.rs-ft em{color:#7a5a3e}
@ .rs-dots{gap:«5»}
@ .rs-dots i{border-radius:50%;background:transparent;box-shadow:inset 0 0 0 «3» #c4582a}
@ .rs-dots i.rs-l{box-shadow:inset 0 0 0 «1» rgba(59,42,30,.45);opacity:1}
@ .rs-card .rs-dots i{flex:none;width:«15»;height:«15»}
@ .rs-tag{border-radius:«3»;background:transparent;box-shadow:inset 0 0 0 «2» currentColor;transform:rotate(-8deg);font-family:"Cactus Classical Serif",serif;font-weight:700}
@ .rs-tag.rs-up{color:#c4582a}
@ .rs-tag.rs-down{color:#5b4a3c}
@ .rs-who{color:#3b2a1e;font-family:"Cactus Classical Serif",serif;padding:0 «8»}
@ .rs-msg{color:#7a5a3e}
"""

T["nte"] = r"""/* 異環：紫黑霓虹、粉框＋青色錯位框、色差數字、黑邊貼紙勝敗 */
@ .rs-card{background:#141026;color:#f3eefe;border:«2» solid #ff4fa8;border-radius:«6»;box-shadow:«5» «5» 0 #3ee6ff}
@ .rs-card.rs-me{box-shadow:«5» «5» 0 #3ee6ff,0 0 «20» rgba(255,79,168,.6)}
@ .rs-fx i:nth-child(1){left:«10»;top:«-4»;width:«50»;height:«10»;background:#3ee6ff;transform:rotate(-4deg)}
@ .rs-wr{font-family:"Rubik",var(--font-num);font-weight:900;font-size:«48»;color:#fff;text-shadow:«-2» 0 #ff4fa8,«2» 0 #3ee6ff}
@ .rs-lab{color:#3ee6ff;letter-spacing:.2em;font-weight:900}
@ .rs-dots{gap:«4»}
@ .rs-dots i{border-radius:«4»;background:#ff4fa8;box-shadow:0 0 0 «2» #000}
@ .rs-dots i.rs-l{background:#3a3456;opacity:1}
@ .rs-card .rs-dots i{height:«12»}
@ .rs-tag{border-radius:«6»;border:«3» solid #000;font-weight:900;transform:rotate(4deg);box-shadow:«3» «3» 0 #000}
@ .rs-tag.rs-up{background:#3ee6ff;color:#000}
@ .rs-tag.rs-down{background:#ff4fa8;color:#000}
@ .rs-who{color:#ff4fa8;font-weight:900;text-shadow:«1» «1» 0 #000}
"""

# ================================================================ 稜鏡原創
PRISM = "#ff4fd8,#ffcc33,#33ffd1,#4f8bff,#b45cff"
T["z2"] = r"""/* 石板・稜彩：粗框斜角、稜彩漸層數字、斜方塊勝敗 */
@ .rs-card{background:#1b1b1f;color:#f5f5f5;border:«3» solid #f5f5f5;border-radius:0;transform:skewX(-4deg);box-shadow:«6» «6» 0 rgba(0,0,0,.6);backdrop-filter:none}
@ .rs-card.rs-cs{transform:none}
@ .rs-card.rs-me{border-image:linear-gradient(90deg,PRISM) 1}
@ .rs-fx i:nth-child(1){left:0;right:0;bottom:0;height:«5»;background:linear-gradient(90deg,PRISM)}
@ .rs-wr{font-family:var(--font-num);font-weight:900;font-size:«50»;background:linear-gradient(100deg,PRISM);-webkit-background-clip:text;background-clip:text;color:transparent}
@ .rs-wr.rs-lo{background:none;color:#9a9aa3}
@ .rs-lab{color:#f5f5f5;font-weight:900;letter-spacing:.2em}
@ .rs-dots{gap:«3»}
@ .rs-dots i{border-radius:0;background:linear-gradient(135deg,#ffb3c7,#9fe8ff);transform:skewX(-18deg)}
@ .rs-dots i.rs-l{background:#3b3b42;opacity:1}
@ .rs-card .rs-dots i{height:«12»}
@ .rs-tag{border-radius:0;transform:skewX(-10deg);box-shadow:none;font-weight:900}
@ .rs-tag.rs-up{background:linear-gradient(90deg,#ffb3c7,#fff6a8,#9fe8ff);color:#111}
@ .rs-tag.rs-down{background:#3b3b42;color:#ddd}
@ .rs-who{font-weight:900}
""".replace("PRISM", PRISM)

T["z1"] = r"""/* 石板・螢光綠：方塊框＋黑色硬陰影、等寬終端機字、像素方塊勝敗、> 提示字元 */
@ .rs-card{background:#1f1f1f;color:#f5f5f0;border:«2» solid #cde31c;border-radius:0;box-shadow:«6» «6» 0 #000;backdrop-filter:none}
@ .rs-card.rs-me{background:#2a2d14}
@ .rs-fx i:nth-child(1){right:«10»;top:«10»;width:«10»;height:«16»;background:#cde31c}
@ .rs-wr{font-family:ui-monospace,"Cascadia Mono",Consolas,monospace;font-weight:700;font-size:«44»;color:#cde31c}
@ .rs-wr.rs-lo{color:#8c8c84}
@ .rs-lab{font-family:ui-monospace,Consolas,monospace;color:#cde31c;letter-spacing:0}
@ .rs-lab::before{content:"> "}
@ .rs-rec,.rs-ft{font-family:ui-monospace,Consolas,monospace}
@ .rs-dots{gap:«3»}
@ .rs-dots i{border-radius:0;background:#cde31c}
@ .rs-dots i.rs-l{background:transparent;box-shadow:inset 0 0 0 «2» #55554f;opacity:1}
@ .rs-card .rs-dots i{flex:none;width:«13»;height:«13»}
@ .rs-tag{border-radius:0;font-family:ui-monospace,Consolas,monospace;box-shadow:none}
@ .rs-tag.rs-up{background:#cde31c;color:#1f1f1f}
@ .rs-tag.rs-down{background:#000;color:#cde31c;box-shadow:inset 0 0 0 «1» #cde31c}
@ .rs-who{font-family:ui-monospace,Consolas,monospace;color:#cde31c}
@ .rs-who::before{content:"$ ";color:#8c8c84}
"""

T["p1"] = r"""/* 全像：黑玻璃、彩虹邊、全像箔數字、膠囊勝敗 */
@ .rs-card{background:linear-gradient(rgba(10,10,14,.88),rgba(10,10,14,.88)) padding-box,linear-gradient(120deg,#ffb3c7,#b8ffcf,#a9b8ff,#ffb3c7) border-box;
  border:«2» solid transparent;border-radius:«12»;color:#f4f4fb}
@ .rs-card.rs-me{box-shadow:0 0 «18» rgba(169,184,255,.55)}
@ .rs-fx i:nth-child(1){inset:0;background:linear-gradient(115deg,transparent 30%,rgba(255,255,255,.08) 45%,rgba(184,255,207,.08) 50%,transparent 62%)}
@ .rs-wr{font-family:var(--font-num);font-weight:800;font-size:«48»;background:linear-gradient(100deg,#ffb3c7,#fff6c8,#b8ffcf,#a9b8ff);-webkit-background-clip:text;background-clip:text;color:transparent}
@ .rs-wr.rs-lo{background:none;color:#9aa0b4}
@ .rs-lab{letter-spacing:.3em;color:#c9cdf0}
@ .rs-dots{gap:«4»}
@ .rs-dots i{border-radius:999px;background:linear-gradient(90deg,#ffb3c7,#b8ffcf,#a9b8ff)}
@ .rs-dots i.rs-l{background:rgba(255,255,255,.14);opacity:1}
@ .rs-card .rs-dots i{height:«9»}
@ .rs-tag{border-radius:999px;box-shadow:none}
@ .rs-tag.rs-up{background:linear-gradient(90deg,#ffb3c7,#b8ffcf);color:#111}
@ .rs-tag.rs-down{background:rgba(255,255,255,.12);color:#c9cdf0}
"""

T["p2"] = r"""/* 珠光：淺色珍珠、柔和粉彩、泡泡勝敗 */
@ .rs-card{background:linear-gradient(150deg,#fff,#f6eefc 60%,#eef9ff);color:#3a3550;border:«1» solid rgba(226,199,255,.9);border-radius:«18»;box-shadow:0 «8» «20» rgba(60,40,90,.25);backdrop-filter:none}
@ .rs-card.rs-me{box-shadow:0 0 0 «3» #ffd1dc,0 «8» «20» rgba(60,40,90,.25)}
@ .rs-fx i:nth-child(1){right:«16»;top:«10»;width:«26»;height:«26»;border-radius:50%;background:radial-gradient(circle at 30% 30%,#fff,#ffd1dc 60%,#e2c7ff)}
@ .rs-fx i:nth-child(2){right:«48»;top:«26»;width:«12»;height:«12»;border-radius:50%;background:radial-gradient(circle at 30% 30%,#fff,#bfefff)}
@ .rs-wr{font-family:var(--font-num);font-weight:700;font-size:«46»;color:#b36fd6}
@ .rs-wr.rs-lo{color:#9a96ad}
@ .rs-lab{color:#b39ac9;letter-spacing:.3em}
@ .rs-rec,.rs-ft b{color:#3a3550}
@ .rs-rec small,.rs-ft,.rs-rec>div span,.rs-ft em{color:#8a84a3}
@ .rs-dots{gap:«5»}
@ .rs-dots i{border-radius:50%;background:radial-gradient(circle at 30% 30%,#fff,#ffb7cb 55%,#d6a8ff)}
@ .rs-dots i.rs-l{background:radial-gradient(circle at 30% 30%,#fff,#dfe6ee);opacity:1}
@ .rs-card .rs-dots i{flex:none;width:«15»;height:«15»}
@ .rs-tag{border-radius:999px;box-shadow:inset 0 0 0 «1» rgba(179,111,214,.4)}
@ .rs-tag.rs-up{background:linear-gradient(90deg,#ffd1dc,#e2c7ff);color:#5a3a78}
@ .rs-tag.rs-down{background:#eef1f6;color:#7d7a90}
@ .rs-msg{color:#8a84a3}
"""

T["p3"] = r"""/* 切面：切角晶體、三色錯位框（色散）、六角切面勝敗 */
@ .rs-card{background:linear-gradient(150deg,rgba(28,24,40,.92),rgba(14,14,22,.92));color:#f2eefc;border:0;border-radius:0;
  clip-path:polygon(«16» 0,calc(100% - «16») 0,100% «16»,100% calc(100% - «16»),calc(100% - «16») 100%,«16» 100%,0 calc(100% - «16»),0 «16»)}
@ .rs-fx i:nth-child(1){inset:«3»;clip-path:inherit;box-shadow:inset «2» 0 0 #ffd89b,inset «-2» 0 0 #9fe8ff,inset 0 «2» 0 #d7a8ff}
@ .rs-card.rs-me .rs-fx i:nth-child(2){inset:0;background:linear-gradient(135deg,rgba(255,216,155,.18),transparent 40%,rgba(159,232,255,.18))}
@ .rs-wr{font-family:var(--font-num);font-weight:800;font-size:«48»;color:#fff;text-shadow:«-2» 0 rgba(255,216,155,.8),«2» 0 rgba(159,232,255,.8),0 «2» rgba(215,168,255,.7)}
@ .rs-wr.rs-lo{color:#a4a0b6;text-shadow:none}
@ .rs-lab{color:#d7a8ff;letter-spacing:.3em}
@ .rs-dots{gap:«3»}
@ .rs-dots i{border-radius:0;background:linear-gradient(135deg,#ffd89b,#9fe8ff 50%,#d7a8ff);clip-path:polygon(25% 0,75% 0,100% 50%,75% 100%,25% 100%,0 50%)}
@ .rs-dots i.rs-l{background:#3a3550;opacity:1}
@ .rs-card .rs-dots i{flex:none;width:«18»;height:«14»}
@ .rs-tag{border-radius:0;box-shadow:none;clip-path:polygon(«6» 0,calc(100% - «6») 0,100% 50%,calc(100% - «6») 100%,«6» 100%,0 50%);padding:«2» «12»}
@ .rs-tag.rs-up{background:linear-gradient(90deg,#ffd89b,#9fe8ff);color:#111}
@ .rs-tag.rs-down{background:#3a3550;color:#d8d2ea}
"""

T["b"] = r"""/* 稜鏡（石墨）：安靜的石墨面板、頂端一條金線、細圓點勝敗、細框標籤 */
@ .rs-card{background:rgba(32,32,36,.9);color:#ededee;border:«1» solid rgba(255,255,255,.12);border-radius:«8»}
@ .rs-card.rs-me{border-color:#e7b54a}
@ .rs-fx i:nth-child(1){left:«14»;right:«14»;top:0;height:«2»;background:linear-gradient(90deg,transparent,#e7b54a,#c6a8ff,transparent)}
@ .rs-wr{font-family:var(--font-num);font-weight:600;font-size:«44»;color:#ededee}
@ .rs-wr.rs-hi{color:#e7b54a}
@ .rs-wr.rs-lo{color:#8f8f96}
@ .rs-lab{letter-spacing:.3em;color:#9b9ba3}
@ .rs-dots{gap:«6»}
@ .rs-dots i{border-radius:50%;background:#e7b54a}
@ .rs-dots i.rs-l{background:#4a4a52;opacity:1}
@ .rs-card .rs-dots i{flex:none;width:«10»;height:«10»}
@ .rs-tag{border-radius:«4»;background:transparent;box-shadow:inset 0 0 0 «1» currentColor}
@ .rs-tag.rs-up{color:#e7b54a}
@ .rs-tag.rs-down{color:#9b9ba3}
"""

T["a"] = r"""/* 鍛金：深藍底、浮雕金數字、斜角金框、斜面金塊勝敗 */
@ .rs-card{background:linear-gradient(#152030,#0f161d);color:#ece4d0;border:«2» solid #c8a35a;border-radius:0;
  clip-path:polygon(«10» 0,calc(100% - «10») 0,100% «10»,100% calc(100% - «10»),calc(100% - «10») 100%,«10» 100%,0 calc(100% - «10»),0 «10»);box-shadow:none}
@ .rs-fx i:nth-child(1){inset:«4»;border:«1» solid rgba(200,163,90,.35)}
@ .rs-card.rs-me .rs-fx i:nth-child(2){inset:0;box-shadow:inset 0 0 «22» rgba(200,163,90,.45)}
@ .rs-wr{font-family:var(--font-num);font-weight:800;font-size:«48»;background:linear-gradient(#fff1c9,#c8a35a 55%,#7d5f28);-webkit-background-clip:text;background-clip:text;color:transparent;
  filter:drop-shadow(0 «2» 0 rgba(0,0,0,.6))}
@ .rs-wr.rs-lo{background:linear-gradient(#d9dde3,#7c8694);-webkit-background-clip:text;background-clip:text}
@ .rs-lab{color:#c8a35a;letter-spacing:.35em}
@ .rs-dots{gap:«4»}
@ .rs-dots i{border-radius:«2»;background:linear-gradient(#fff1c9,#c8a35a 50%,#7d5f28)}
@ .rs-dots i.rs-l{background:linear-gradient(#2a3644,#1a232e);box-shadow:inset 0 0 0 «1» #3a4757;opacity:1}
@ .rs-card .rs-dots i{height:«11»}
@ .rs-tag{border-radius:0;box-shadow:inset 0 «1» 0 rgba(255,255,255,.5),0 «2» 0 rgba(0,0,0,.5)}
@ .rs-tag.rs-up{background:linear-gradient(#f3dc9e,#c8a35a);color:#2a1f0a}
@ .rs-tag.rs-down{background:linear-gradient(#3a4757,#253141);color:#ece4d0}
@ .rs-who{color:#e8cf95;letter-spacing:.08em}
"""

T["c"] = r"""/* 戰報：舊報紙、黑墨粗襯線數字＋紅色麥克筆底線、號外章、打勾打叉勝敗 */
@ .rs-card{background:#f1ece2;color:#17130e;border:«2» solid #17130e;border-radius:0;box-shadow:«5» «5» 0 #17130e;backdrop-filter:none}
@ .rs-card.rs-me{box-shadow:«5» «5» 0 #d23a29}
@ .rs-fx i:nth-child(1){left:«8»;right:«8»;top:«6»;height:«3»;border-top:«1» solid #17130e;border-bottom:«1» solid #17130e}
@ .rs-fx i:nth-child(2){right:«10»;bottom:«6»;font:900 «12»/1 "Noto Serif TC",serif;color:rgba(23,19,14,.35);letter-spacing:.2em}
@ .rs-fx i:nth-child(2)::before{content:"戰報"}
@ .rs-top{margin-top:«4»}
@ .rs-wr{font-family:"Noto Serif TC",serif;font-weight:900;font-size:«48»;color:#17130e;background:linear-gradient(transparent 62%,rgba(210,58,41,.55) 62% 88%,transparent 88%)}
@ .rs-lab{background:#d23a29;color:#f1ece2;padding:«1» «6»;font-family:"Noto Serif TC",serif;font-weight:900;letter-spacing:.2em;transform:rotate(-4deg)}
@ .rs-rec,.rs-ft b{color:#17130e}
@ .rs-rec small,.rs-ft,.rs-rec>div span,.rs-ft em{color:#5b544a}
@ .rs-dots{gap:«4»}
@ .rs-dots i{border-radius:0;background:#17130e;clip-path:polygon(14% 52%,0 66%,38% 100%,100% 22%,86% 8%,38% 72%)}
@ .rs-dots i.rs-l{background:#d23a29;clip-path:polygon(0 14%,14% 0,50% 36%,86% 0,100% 14%,64% 50%,100% 86%,86% 100%,50% 64%,14% 100%,0 86%,36% 50%);opacity:1}
@ .rs-card .rs-dots i{flex:none;width:«15»;height:«15»}
@ .rs-tag{border-radius:«3»;background:transparent;box-shadow:inset 0 0 0 «2» currentColor;transform:rotate(-7deg);font-family:"Noto Serif TC",serif;font-weight:900}
@ .rs-tag.rs-up{color:#d23a29}
@ .rs-tag.rs-down{color:#17130e}
@ .rs-who{font-family:"Noto Serif TC",serif;font-weight:900;color:#17130e;margin-top:«6»}
@ .rs-msg{color:#5b544a}
"""

SUBS = {
    "CORNERS_STRINOVA": corners("#2b2d33", "«16»", "«3»"),
    "CORNERS_GF2": corners("#f07320", "«18»", "«3»"),
}


CARD_ONLY = (".rs-wr", ".rs-lab", ".rs-rec", ".rs-ft", ".rs-who", ".rs-top", ".rs-msg", ".rs-big")


def scope(tid: str, css: str) -> str:
    """每條規則的每個選擇器都加上 [data-dir=id]；數字／文字類只套在卡片上（主視窗名單只吃格子和標籤的造型）"""
    def fix(m):
        parts = []
        for p in m.group(1).split(","):
            p = p.strip()
            if p.startswith("@ "):
                p = p[2:]
            if p.startswith(CARD_ONLY):
                p = ".rs-card " + p
            parts.append(f"[data-dir={tid}] {p}")
        return ",".join(parts) + "{"
    return re.sub(r"^(@ [^{]+)\{", fix, css, flags=re.M)


def build() -> str:
    out = [HEAD]
    for tid, css in T.items():
        for k, v in SUBS.items():
            css = css.replace(k, v)
        out.append(scope(tid, css))
    css = "\n".join(out)
    css = re.sub(r"«(-?[\d.]+)»", lambda m: f"calc(var(--u,1px)*{m.group(1)})", css)
    assert "@ " not in css and "«" not in css, "未替換的符號"
    return css


if __name__ == "__main__":
    css = build()
    OUT.write_text(css, encoding="utf-8", newline="\n")
    print(f"{OUT.name}: {len(css) // 1024} KB, {len(T)} 個風格")
