"""產生 ui/tm.css：「質變」類海克斯的特效，每個風格各一套。

寫法：«12» 會換成 calc(var(--px)*12)（浮層依螢幕高度縮放的單位）。
主視窗用固定 px；浮層用 «»。改完執行：python tools/build_tm_css.py
"""
import re
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "ui" / "tm.css"


def brackets(color: str, length: str, thick: str) -> str:
    """四個角的 L 形角標（用 8 層漸層畫）"""
    g = f"linear-gradient({color},{color})"
    parts = []
    for pos in ("0 0", "100% 0", "0 100%", "100% 100%"):
        parts += [f"{g} {pos}/{length} {thick}", f"{g} {pos}/{thick} {length}"]
    return "background:" + ",".join(parts) + ";background-repeat:no-repeat"


NOMASK = "-webkit-mask:none;mask:none;padding:0"
FRAME = "-webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude"
ITEMS = ":is(.rw,.cx,.li,.fix-it,.mh-augs span).tm"
ICON = ":is(.tm img,img.tm)"

CSS = r"""/* 由 tools/build_tm_css.py 產生，不要直接改這個檔
   「質變」類海克斯（質變：金級／稜鏡／大混亂）的特效，每個風格各有一套。
   主視窗：圖示外框、名稱前的「質變」徽章、整列的光效；
   選海克斯浮層：卡片外框（::before）、光暈（::after）、裝飾（s）、粒子（i ×6）、標籤（b）。
   設定關掉動畫（body.no-motion）或系統要求減少動態時全部靜止；遊戲中常駐的小視窗本來就不動。 */
@property --tm-ang{syntax:"<angle>";inherits:false;initial-value:0deg}
:root{
  --tm-star4:polygon(50% 0,61% 39%,100% 50%,61% 61%,50% 100%,39% 61%,0 50%,39% 39%);
  --tm-star5:polygon(50% 0,61% 35%,98% 35%,68% 57%,79% 91%,50% 70%,21% 91%,32% 57%,2% 35%,39% 35%);
  --tm-diamond:polygon(50% 0,100% 50%,50% 100%,0 50%);
  --tm-tri:polygon(50% 0,100% 100%,0 100%);
  --tm-hex:polygon(25% 5%,75% 5%,100% 50%,75% 95%,25% 95%,0 50%);
  --tm-plus:polygon(40% 0,60% 0,60% 40%,100% 40%,100% 60%,60% 60%,60% 100%,40% 100%,40% 60%,0 60%,0 40%,40% 40%);
  --tm-para:polygon(30% 0,100% 0,70% 100%,0 100%);
}
/* 種類配色（風格沒有指定時用） */
.tm-gold{--tm-k:#ffc21a;--tm-c:#fff1a8,#ffc21a,#b97700,#ffe066,#fff1a8;--tm-glow:rgba(255,190,40,.85);--tm-sheen:rgba(255,220,110,.42);--tm-t:#ffd75e}
.tm-prism{--tm-k:#c77dff;--tm-c:#ff4fd8,#ffcc33,#33ffd1,#4f8bff,#b45cff,#ff4fd8;--tm-glow:rgba(170,120,255,.85);--tm-sheen:rgba(214,180,255,.45);--tm-t:#f1e4ff}
.tm-chaos{--tm-k:#ff2450;--tm-c:#ff2450,#ff8a1f,#d63cff,#5b1cff,#ff2450;--tm-glow:rgba(255,40,110,.8);--tm-sheen:rgba(255,80,140,.38);--tm-t:#ff8aa5}

@keyframes tm-spin{to{--tm-ang:360deg}}
@keyframes tm-flow{to{background-position:0 0,-200% 0}}
@keyframes tm-slide{to{background-position:-200% 0}}
@keyframes tm-sweep{0%,45%{background-position:160% 0}100%{background-position:-60% 0}}
@keyframes tm-twinkle{0%,100%{opacity:.25;transform:scale(.7)}50%{opacity:1;transform:scale(1)}}
@keyframes tm-pop{0%,100%{transform:scale(.7) rotate(0)}40%{transform:scale(1.15) rotate(24deg)}60%{transform:scale(1) rotate(16deg)}}
@keyframes tm-rise{0%{opacity:0;transform:translateY(0) scale(.6)}20%{opacity:1}100%{opacity:0;transform:translateY(calc(var(--px,1px)*-110)) scale(1)}}
@keyframes tm-breathe{50%{opacity:.4}}
@keyframes tm-blink{0%,55%{opacity:1}56%,100%{opacity:.2}}
@keyframes tm-shake{0%,100%{transform:translate(0,0) rotate(-2deg)}25%{transform:translate(calc(var(--px,1px)*3),calc(var(--px,1px)*-2)) rotate(-1deg)}50%{transform:translate(calc(var(--px,1px)*-2),calc(var(--px,1px)*2)) rotate(-3deg)}75%{transform:translate(calc(var(--px,1px)*2),calc(var(--px,1px)*1)) rotate(-1.5deg)}}
@keyframes tm-scan{0%{transform:translateY(-100%);opacity:0}10%,85%{opacity:1}100%{transform:translateY(1000%);opacity:0}}
@keyframes tm-glitch{0%,84%,100%{transform:translate(calc(var(--px,1px)*5),calc(var(--px,1px)*-3));clip-path:none}87%{transform:translate(calc(var(--px,1px)*14),0);clip-path:inset(10% 0 60% 0)}90%{transform:translate(calc(var(--px,1px)*-8),0);clip-path:inset(55% 0 12% 0)}93%{transform:translate(calc(var(--px,1px)*9),calc(var(--px,1px)*4))}}
@keyframes tm-orbit{to{transform:rotate(1turn)}}
@keyframes tm-march{to{background-position:var(--tm-march,40px) 0}}
@keyframes tm-march-b{to{background-position:var(--tm-march,40px) 100%}}
@keyframes tm-pulse{50%{transform:scale(1.02);opacity:.65}}
@keyframes tm-float{50%{transform:translateY(calc(var(--px,1px)*-10))}}
@keyframes tm-corners{0%,49.9%{background-position:0 0,100% 100%,0 0}50%,100%{background-position:100% 0,0 100%,0 0}}
@keyframes tm-disperse{0%,100%{transform:translate(calc(var(--px,1px)*-5),0)}50%{transform:translate(calc(var(--px,1px)*5),calc(var(--px,1px)*2))}}
@keyframes tm-stamp{0%{transform:translateX(-50%) rotate(-6deg) scale(1.5);opacity:0}30%{transform:translateX(-50%) rotate(-6deg) scale(.95);opacity:1}40%,100%{transform:translateX(-50%) rotate(-6deg) scale(1)}}

/* ================================================================ 共用骨架（＝稜鏡原創風格的預設樣子） */
ICON{box-sizing:border-box;border:2px solid transparent!important;outline:none!important;
  background:linear-gradient(#15151d,#15151d) padding-box,conic-gradient(from var(--tm-ang),var(--tm-c)) border-box!important;
  box-shadow:0 0 8px var(--tm-glow)!important;animation:tm-spin 3s linear infinite}
.aug.tm .ic{box-shadow:inset 0 0 0 2px transparent,0 0 10px var(--tm-glow)}
.tm-b{font-style:normal;display:inline-block;margin-right:.35em;padding:0 .4em;border:1px solid transparent;border-radius:3px;
  font-size:.8em;font-weight:900;letter-spacing:.06em;line-height:1.45;vertical-align:.08em;white-space:nowrap;color:var(--tm-t);
  text-shadow:0 0 6px var(--tm-glow);
  background:linear-gradient(#15151d,#15151d) padding-box,linear-gradient(90deg,var(--tm-c),var(--tm-c)) border-box;background-size:100% 100%,200% 100%;
  animation:tm-flow 2.4s linear infinite}
ITEMS{background-image:linear-gradient(105deg,transparent 35%,var(--tm-sheen) 50%,transparent 65%);
  background-size:250% 100%;background-repeat:no-repeat;background-position:160% 0;animation:tm-sweep 4s ease-in-out infinite}
.cx.tm{border-color:transparent;box-shadow:0 0 0 1px var(--tm-glow),0 0 14px -2px var(--tm-glow)}
.cx.tm img{width:44px;height:44px}

.tm-ring{position:absolute;pointer-events:none}
.tm-ring::before{content:"";position:absolute;inset:«-12»;border-radius:«20»;padding:«7»;
  background:conic-gradient(from var(--tm-ang),var(--tm-c));FRAME;animation:tm-spin 3.5s linear infinite}
.tm-ring::after{content:"";position:absolute;inset:«-12»;border-radius:«20»;box-shadow:0 0 «46» «4» var(--tm-glow),inset 0 0 «44» var(--tm-glow)}
.tm-ring s{display:none;position:absolute;text-decoration:none}
.tm-ring i{position:absolute;width:«40»;aspect-ratio:1;translate:-50% -50%;
  background:radial-gradient(circle,#fff 0 12%,var(--tm-glow) 30%,transparent 62%);clip-path:var(--tm-star4);animation:tm-twinkle 1.8s ease-in-out infinite}
.tm-ring i:nth-child(2){left:0;top:6%}
.tm-ring i:nth-child(3){left:100%;top:22%;animation-delay:-.5s}
.tm-ring i:nth-child(4){left:96%;top:88%;animation-delay:-1s;width:«28»}
.tm-ring i:nth-child(5){left:4%;top:70%;animation-delay:-1.3s;width:«28»}
.tm-ring i:nth-child(6){left:52%;top:0;animation-delay:-.8s}
.tm-ring i:nth-child(7){left:100%;top:60%;animation-delay:-.2s;width:«24»}
.tm-ring b{position:absolute;left:50%;bottom:«-26»;transform:translateX(-50%);z-index:1;white-space:nowrap;
  font:900 «22»/1 var(--font-disp,inherit);letter-spacing:.2em;padding:«7» «16» «7» «20»;
  color:var(--tm-t);text-shadow:0 0 «10» var(--tm-glow);border:«2» solid transparent;border-radius:«6»;
  background:linear-gradient(#15151d,#15151d) padding-box,linear-gradient(90deg,var(--tm-c),var(--tm-c)) border-box;background-size:100% 100%,200% 100%;
  animation:tm-flow 2.4s linear infinite}
.tm-ring b::before{content:"✦ "}
.tm-ring b::after{content:" ✦"}

/* ================================================================ 紅黑白・打擊感 */
/* P5 皇家版：紅框亂抖＋白黑錯位框、紅白星芒、勒索信式標籤 */
[data-dir=p5r] :is(.tm,.tm-ring){--tm-glow:rgba(230,0,18,.7);--tm-sheen:rgba(230,0,18,.5)}
[data-dir=p5r] .tm-ring::before{inset:«-16»;border-radius:0;padding:«10»;background:#e60012;animation:tm-shake .5s steps(2) infinite}
[data-dir=p5r] .tm-ring::after{inset:«-16»;border-radius:0;box-shadow:«16» «16» 0 «-2» rgba(0,0,0,.9),0 0 «50» rgba(230,0,18,.5)}
[data-dir=p5r] .tm-ring s{display:block;inset:«-28» «-6» «-4» «-26»;border:«5» solid #fff;outline:«8» solid #000;transform:rotate(2deg)}
[data-dir=p5r] .tm-ring i{width:«58»;background:#e60012;clip-path:var(--p5-star,var(--tm-star5));animation:tm-pop 1.1s steps(3) infinite}
[data-dir=p5r] .tm-ring i:nth-child(odd){background:#fff}
[data-dir=p5r] .tm-ring b{font-family:"Dela Gothic One",var(--font-disp);font-weight:400;letter-spacing:.08em;color:#fff;background:#000;
  border:«3» solid #fff;border-radius:0;box-shadow:«8» «8» 0 #e60012;transform:translateX(-50%) rotate(-5deg) skewX(-10deg);text-shadow:none;animation:none;padding:«8» «22»}
[data-dir=p5r] .tm-ring b::before{content:"★";color:#e60012;margin-right:.25em}
[data-dir=p5r] .tm-ring b::after{content:""}
[data-dir=p5r] .tm-b{background:#e60012;color:#fff;border:1px solid #fff;border-radius:0;box-shadow:2px 2px 0 #000;transform:skewX(-12deg) rotate(-3deg);
  text-shadow:none;animation:none;font-family:"Dela Gothic One",var(--font-disp);font-weight:400}
[data-dir=p5r] ICON{border-radius:0!important;border-color:#e60012!important;background:#15151d!important;box-shadow:3px 3px 0 #000,0 0 0 1px #fff!important;transform:rotate(-4deg);animation:none}
[data-dir=p5r] ITEMS{background-image:linear-gradient(110deg,transparent 42%,rgba(230,0,18,.6) 42% 50%,#000 50% 52%,transparent 52%)}

/* P5X 夜幕魅影：白色預告信卡框、紅色色塊在四角跳動、紅黑菱形 */
[data-dir=p5x] :is(.tm,.tm-ring){--tm-glow:rgba(229,0,18,.55);--tm-sheen:rgba(229,0,18,.4)}
[data-dir=p5x] .tm-ring::before{inset:«-14»;border-radius:0;padding:«9»;
  background:linear-gradient(#e50012,#e50012) 0 0/«70» «70» no-repeat,linear-gradient(#e50012,#e50012) 100% 100%/«70» «70» no-repeat,#fff;animation:tm-corners 1.4s infinite}
[data-dir=p5x] .tm-ring::after{inset:«-14»;border-radius:0;box-shadow:0 0 0 «2» #111,0 0 «40» rgba(229,0,18,.45)}
[data-dir=p5x] .tm-ring s{display:block;inset:«-3»;border:«2» solid #111}
[data-dir=p5x] .tm-ring i{background:#e50012;clip-path:var(--tm-diamond);width:«30»}
[data-dir=p5x] .tm-ring i:nth-child(odd){background:#111;box-shadow:none}
[data-dir=p5x] .tm-ring b{background:#fff;color:#e50012;border:«3» solid #111;border-radius:0;text-shadow:none;animation:none;
  transform:translateX(-50%) rotate(4deg);box-shadow:«6» «6» 0 #e50012}
[data-dir=p5x] .tm-ring b::before,[data-dir=p5x] .tm-ring b::after{content:"◆";color:#111;margin:0 .3em}
[data-dir=p5x] .tm-b{background:#fff;color:#e50012;border:1px solid #111;border-radius:0;box-shadow:2px 2px 0 #e50012;transform:rotate(2deg);text-shadow:none;animation:none}
[data-dir=p5x] ICON{border-radius:0!important;border-color:#fff!important;background:#15151d!important;box-shadow:0 0 0 1px #111,3px -3px 0 #e50012!important;animation:none}
[data-dir=p5x] ITEMS{background-image:linear-gradient(100deg,transparent 45%,rgba(229,0,18,.45) 45% 55%,transparent 55%)}

/* 卡拉彼丘：深灰戰術角標、紅白警示膠帶、紅色十字 */
[data-dir=strinova] :is(.tm,.tm-ring){--tm-glow:rgba(239,58,76,.5);--tm-sheen:rgba(239,58,76,.35)}
[data-dir=strinova] .tm-ring::before{inset:«-14»;border-radius:0;NOMASK;BRK_STRINOVA;animation:tm-pulse 1.6s ease-in-out infinite}
[data-dir=strinova] .tm-ring::after{inset:«-6»;border-radius:0;box-shadow:inset 0 0 0 «2» rgba(239,58,76,.95),0 0 «30» rgba(239,58,76,.45)}
[data-dir=strinova] .tm-ring s{display:block;left:«-30»;top:«-34»;width:55%;height:«16»;transform:rotate(-4deg);
  background:repeating-linear-gradient(45deg,#ef3a4c 0 «10»,#fff 0 «20»);box-shadow:0 «2» «4» rgba(0,0,0,.35);--tm-march:«28.28»;animation:tm-march 1s linear infinite}
[data-dir=strinova] .tm-ring i{background:#ef3a4c;clip-path:var(--tm-plus);width:«30»}
[data-dir=strinova] .tm-ring i:nth-child(odd){background:#fff}
[data-dir=strinova] .tm-ring b{background:#2b2d33;color:#fff;border:0;border-left:«10» solid #ef3a4c;border-radius:«2»;text-shadow:none;animation:none;letter-spacing:.12em}
[data-dir=strinova] .tm-ring b::before{content:""}
[data-dir=strinova] .tm-ring b::after{content:" //";color:#ef3a4c}
[data-dir=strinova] .tm-b{background:#2b2d33;color:#fff;border:0;border-left:3px solid #ef3a4c;border-radius:2px;text-shadow:none;animation:none}
[data-dir=strinova] ICON{border-radius:3px!important;border-color:#2b2d33!important;background:#15151d!important;box-shadow:2px 2px 0 #ef3a4c!important;animation:none}
[data-dir=strinova] ITEMS{background-image:repeating-linear-gradient(45deg,rgba(239,58,76,.28) 0 6px,transparent 0 12px);background-size:100% 3px;background-position:0 100%;--tm-march:16.97px;animation:tm-march-b .8s linear infinite}

/* 戰雙帕彌什：紅色警報框閃爍、掃描線、警示三角 */
[data-dir=pgr] :is(.tm,.tm-ring){--tm-glow:rgba(215,38,61,.75);--tm-sheen:rgba(215,38,61,.45)}
[data-dir=pgr] .tm-ring::before{inset:«-12»;border-radius:«4»;padding:«6»;background:#ff2e4a;animation:tm-breathe .9s ease-in-out infinite}
[data-dir=pgr] .tm-ring::after{inset:«-12»;border-radius:«4»;box-shadow:0 0 «40» «2» rgba(215,38,61,.6),inset 0 0 «30» rgba(215,38,61,.45);animation:tm-breathe .9s ease-in-out infinite}
[data-dir=pgr] .tm-ring s{display:block;left:0;right:0;top:0;height:10%;background:linear-gradient(transparent,rgba(215,38,61,.55) 50%,transparent);animation:tm-scan 2.2s linear infinite}
[data-dir=pgr] .tm-ring i{background:#d7263d;clip-path:var(--tm-tri);width:«30»;animation:tm-blink .9s steps(1) infinite}
[data-dir=pgr] .tm-ring b{background:#d7263d;color:#16171a;border:0;border-radius:0;text-shadow:none;animation:none;font-family:var(--font-num);letter-spacing:.15em;
  clip-path:polygon(«12» 0,100% 0,100% calc(100% - «12»),calc(100% - «12») 100%,0 100%,0 «12»)}
[data-dir=pgr] .tm-ring b::before{content:"▲ "}
[data-dir=pgr] .tm-ring b::after{content:""}
[data-dir=pgr] .tm-b{background:#d7263d;color:#16171a;border:0;border-radius:0;text-shadow:none;animation:none;clip-path:polygon(5px 0,100% 0,100% calc(100% - 5px),calc(100% - 5px) 100%,0 100%,0 5px)}
[data-dir=pgr] ICON{border-radius:2px!important;border-color:#d7263d!important;background:#15151d!important;box-shadow:0 0 8px rgba(215,38,61,.8)!important;animation:tm-blink 1.2s steps(1) infinite}
[data-dir=pgr] ITEMS{background-image:linear-gradient(90deg,transparent 46%,rgba(215,38,61,.55) 50%,transparent 54%);animation-duration:2.4s}

/* 邊獄公司：黃銅雙線框、餘燼往上飄、血紅斜標籤 */
[data-dir=limbus] :is(.tm,.tm-ring){--tm-glow:rgba(217,169,97,.6);--tm-sheen:rgba(217,169,97,.4)}
[data-dir=limbus] .tm-ring::before{inset:«-12»;border-radius:«2»;padding:«6»;background:linear-gradient(90deg,#8a6a35,#f0cf8a,#8a6a35,#d9a961,#8a6a35);background-size:200% 100%;animation:tm-slide 3s linear infinite}
[data-dir=limbus] .tm-ring::after{inset:«-12»;border-radius:«2»;box-shadow:0 0 «44» «4» rgba(220,60,30,.55),inset 0 0 «36» rgba(220,60,30,.4)}
[data-dir=limbus] .tm-ring s{display:block;inset:«-24»;border:«3» solid #f0cf8a;box-shadow:0 0 «12» rgba(240,207,138,.5)}
[data-dir=limbus] .tm-ring i{width:«18»;clip-path:circle(50%);background:radial-gradient(circle,#ffd08a,#ff6a1a 55%,#a3241a);animation:tm-rise 2.2s ease-out infinite}
[data-dir=limbus] .tm-ring i:nth-child(n+2){top:96%}
[data-dir=limbus] .tm-ring i:nth-child(2){left:12%}[data-dir=limbus] .tm-ring i:nth-child(3){left:30%}[data-dir=limbus] .tm-ring i:nth-child(4){left:62%}
[data-dir=limbus] .tm-ring i:nth-child(5){left:84%}[data-dir=limbus] .tm-ring i:nth-child(6){left:46%}[data-dir=limbus] .tm-ring i:nth-child(7){left:94%}
[data-dir=limbus] .tm-ring b{background:#a3241a;color:#f1dcb0;border:«2» solid #d9a961;border-radius:0;transform:translateX(-50%) skewX(-14deg);text-shadow:none;animation:none;font-family:"Noto Serif TC",serif}
[data-dir=limbus] .tm-ring b::before{content:"— "}
[data-dir=limbus] .tm-ring b::after{content:" —"}
[data-dir=limbus] .tm-b{background:#a3241a;color:#f1dcb0;border:1px solid #d9a961;border-radius:0;transform:skewX(-12deg);text-shadow:none;animation:none;font-family:"Noto Serif TC",serif}
[data-dir=limbus] ICON{border-radius:0!important;border-color:#d9a961!important;background:#1c1410!important;box-shadow:0 0 0 1px #a3241a,0 0 8px rgba(217,169,97,.5)!important;animation:none}
[data-dir=limbus] ITEMS{--tm-sheen:rgba(217,169,97,.35)}

/* ================================================================ 黑底亮色・工業 */
/* 絕區零：螢光黃黑斜紋框會跑、青色貼紙、膠囊標籤 */
[data-dir=zzz] :is(.tm,.tm-ring){--tm-glow:rgba(210,240,0,.55);--tm-sheen:rgba(210,240,0,.35)}
[data-dir=zzz] .tm-ring::before{inset:«-14»;border-radius:«26»;padding:«10»;background:repeating-linear-gradient(45deg,#d2f000 0 «14»,#0a0a0a 0 «28»);--tm-march:«39.6»;animation:tm-march .9s linear infinite}
[data-dir=zzz] .tm-ring::after{inset:«-14»;border-radius:«26»;box-shadow:0 0 0 «3» #0a0a0a,0 0 «36» rgba(210,240,0,.45)}
[data-dir=zzz] .tm-ring s{display:block;left:«-34»;top:«-38»;width:«76»;aspect-ratio:1;border-radius:50%;background:#22dcff;border:«5» solid #0a0a0a;transform:rotate(-12deg);animation:tm-float 1.6s ease-in-out infinite}
[data-dir=zzz] .tm-ring s::before{content:"!!";position:absolute;inset:0;display:grid;place-items:center;font:900 «30»/1 var(--font-disp,inherit);color:#0a0a0a}
[data-dir=zzz] .tm-ring i{background:#d2f000;clip-path:circle(50%);width:«22»;animation:tm-pop 1.2s ease-in-out infinite}
[data-dir=zzz] .tm-ring i:nth-child(odd){background:#22dcff}
[data-dir=zzz] .tm-ring b{background:#d2f000;color:#0a0a0a;border:«4» solid #0a0a0a;border-radius:999px;transform:translateX(-50%) rotate(-4deg);text-shadow:none;animation:none;letter-spacing:.1em}
[data-dir=zzz] .tm-ring b::before{content:""}
[data-dir=zzz] .tm-ring b::after{content:"!!"}
[data-dir=zzz] .tm-b{background:#d2f000;color:#0a0a0a;border:1px solid #0a0a0a;border-radius:999px;transform:rotate(-3deg);text-shadow:none;animation:none}
[data-dir=zzz] ICON{border-color:#d2f000!important;background:#0a0a0a!important;box-shadow:0 0 0 2px #0a0a0a,0 0 8px rgba(210,240,0,.6)!important;animation:none}
[data-dir=zzz] ITEMS{background-image:repeating-linear-gradient(45deg,#d2f000 0 6px,#0a0a0a 0 12px);background-size:100% 3px;background-position:0 100%;--tm-march:16.97px;animation:tm-march-b .7s linear infinite}

/* 終末地：黑色細框、黃色刻度尺會跑、四角十字準星 */
[data-dir=endfield] :is(.tm,.tm-ring){--tm-glow:rgba(255,226,0,.45);--tm-sheen:rgba(255,226,0,.45)}
[data-dir=endfield] .tm-ring::before{inset:«-12»;border-radius:0;padding:«5»;background:#ffe200;animation:none}
[data-dir=endfield] .tm-ring::after{inset:«-12»;border-radius:0;box-shadow:0 0 0 «2» #161616,0 0 «34» rgba(255,226,0,.45)}
[data-dir=endfield] .tm-ring s{display:block;left:«-12»;right:«-12»;top:«-34»;height:«14»;
  background:repeating-linear-gradient(90deg,#ffe200 0 «3»,transparent 0 «16»),linear-gradient(#161616,#161616) 0 100%/100% «3» no-repeat;--tm-march:«16»;animation:tm-march 1.2s linear infinite}
[data-dir=endfield] .tm-ring i{background:#ffe200;clip-path:var(--tm-plus);width:«34»;animation:tm-pulse 1.4s ease-in-out infinite;box-shadow:none}
[data-dir=endfield] .tm-ring i:nth-child(2){left:«-12»;top:«-12»}[data-dir=endfield] .tm-ring i:nth-child(3){left:calc(100% + «12»);top:«-12»}
[data-dir=endfield] .tm-ring i:nth-child(4){left:calc(100% + «12»);top:calc(100% + «12»)}[data-dir=endfield] .tm-ring i:nth-child(5){left:«-12»;top:calc(100% + «12»)}
[data-dir=endfield] .tm-ring i:nth-child(n+6){display:none}
[data-dir=endfield] .tm-ring b{background:#ffe200;color:#161616;border:0;border-radius:0;text-shadow:none;animation:none;font-family:var(--font-num);letter-spacing:.25em}
[data-dir=endfield] .tm-ring b::before{content:""}
[data-dir=endfield] .tm-ring b::after{content:"TRANSMUTE";font-size:.5em;letter-spacing:.15em;margin-left:.6em;vertical-align:.3em}
[data-dir=endfield] .tm-b{background:#ffe200;color:#161616;border:0;border-radius:0;text-shadow:none;animation:none;letter-spacing:.12em}
[data-dir=endfield] ICON{border-radius:0!important;border-color:#ffe200!important;background:#161616!important;box-shadow:0 0 0 1px #161616!important;animation:none}
[data-dir=endfield] ITEMS{background-image:linear-gradient(90deg,transparent 47%,rgba(255,226,0,.6) 50%,transparent 53%)}

/* 明日方舟：白色細框＋藍色角標、光點繞框、黑底白字標籤 */
[data-dir=ark] :is(.tm,.tm-ring){--tm-glow:rgba(0,152,220,.55);--tm-sheen:rgba(0,152,220,.35)}
[data-dir=ark] .tm-ring::before{inset:«-12»;border-radius:0;padding:«4»;background:conic-gradient(from var(--tm-ang),#ececec 0 70%,#0098dc 82%,#fff 88%,#ececec 94%);animation:tm-spin 2.6s linear infinite}
[data-dir=ark] .tm-ring::after{inset:«-12»;border-radius:0;box-shadow:0 0 «36» rgba(0,152,220,.4)}
[data-dir=ark] .tm-ring s{display:block;left:«-12»;top:«-12»;width:«84»;height:«84»;background:#0098dc;clip-path:polygon(0 0,100% 0,0 100%)}
[data-dir=ark] .tm-ring i{background:#0098dc;clip-path:var(--tm-tri);width:«24»}
[data-dir=ark] .tm-ring b{background:#191919;color:#fff;border:0;border-left:«10» solid #0098dc;border-radius:0;text-shadow:none;animation:none}
[data-dir=ark] .tm-ring b::before{content:""}
[data-dir=ark] .tm-ring b::after{content:"TRANSMUTE";font-size:.5em;letter-spacing:.15em;margin-left:.6em;vertical-align:.3em;color:#0098dc}
[data-dir=ark] .tm-b{background:#191919;color:#fff;border:0;border-left:3px solid #0098dc;border-radius:0;text-shadow:none;animation:none}
[data-dir=ark] ICON{border-radius:0!important;border-color:#ececec!important;background:#191919!important;box-shadow:-2px -2px 0 #0098dc!important;animation:none}

/* 少女前線2：橘色角標會呼吸、旋轉的準星、切角標籤 */
[data-dir=gf2] :is(.tm,.tm-ring){--tm-glow:rgba(240,115,32,.55);--tm-sheen:rgba(240,115,32,.4)}
[data-dir=gf2] .tm-ring::before{inset:«-14»;border-radius:0;NOMASK;BRK_GF2;animation:tm-pulse 1.4s ease-in-out infinite}
[data-dir=gf2] .tm-ring::after{inset:«-6»;border-radius:0;box-shadow:0 0 0 «1» rgba(240,115,32,.5),0 0 «30» rgba(240,115,32,.3)}
[data-dir=gf2] .tm-ring s{display:block;left:«-40»;top:«-40»;width:«80»;aspect-ratio:1;border:«3» solid #f07320;border-radius:50%;
  background:linear-gradient(#f07320,#f07320) center/«3» 70% no-repeat,linear-gradient(#f07320,#f07320) center/70% «3» no-repeat;animation:tm-orbit 5s linear infinite}
[data-dir=gf2] .tm-ring i{background:#f07320;clip-path:var(--tm-plus);width:«24»}
[data-dir=gf2] .tm-ring b{background:#f07320;color:#17181a;border:0;border-radius:0;text-shadow:none;animation:none;font-family:var(--font-num);
  clip-path:polygon(«12» 0,100% 0,100% calc(100% - «12»),calc(100% - «12») 100%,0 100%,0 «12»)}
[data-dir=gf2] .tm-ring b::before{content:"◢ "}
[data-dir=gf2] .tm-ring b::after{content:""}
[data-dir=gf2] .tm-b{background:#f07320;color:#17181a;border:0;border-radius:0;text-shadow:none;animation:none;clip-path:polygon(5px 0,100% 0,100% calc(100% - 5px),calc(100% - 5px) 100%,0 100%,0 5px)}
[data-dir=gf2] ICON{border-radius:0!important;border-color:#f07320!important;background:#17181a!important;box-shadow:0 0 6px rgba(240,115,32,.6)!important;animation:none}

/* 妮姬：青色科技框、往下掃的掃描線、六角形粒子、白卡藍表頭標籤 */
[data-dir=nikke] :is(.tm,.tm-ring){--tm-glow:rgba(56,200,255,.65);--tm-sheen:rgba(56,200,255,.4)}
[data-dir=nikke] .tm-ring::before{inset:«-12»;border-radius:«8»;padding:«4»;background:linear-gradient(180deg,#38c8ff,#bdefff,#38c8ff);animation:none}
[data-dir=nikke] .tm-ring::after{inset:«-12»;border-radius:«8»;box-shadow:0 0 «40» rgba(56,200,255,.55),inset 0 0 «36» rgba(56,200,255,.35)}
[data-dir=nikke] .tm-ring s{display:block;left:0;right:0;top:0;height:9%;background:linear-gradient(transparent,rgba(56,200,255,.6) 50%,transparent);animation:tm-scan 1.8s linear infinite}
[data-dir=nikke] .tm-ring i{background:rgba(56,200,255,.85);clip-path:var(--tm-hex);width:«26»}
[data-dir=nikke] .tm-ring b{background:linear-gradient(#38c8ff 0 «8»,#f1f6fb «8»);color:#08111e;border:0;border-radius:«4»;text-shadow:none;animation:none;padding-top:«13»}
[data-dir=nikke] .tm-ring b::before,[data-dir=nikke] .tm-ring b::after{content:""}
[data-dir=nikke] .tm-b{background:#f1f6fb;color:#08111e;border:0;border-top:3px solid #38c8ff;border-radius:2px;text-shadow:none;animation:none}
[data-dir=nikke] ICON{border-radius:6px!important;border-color:#38c8ff!important;background:#08111e!important;box-shadow:0 0 8px rgba(56,200,255,.7)!important;animation:none}

/* 塵白禁區：亮藍流光框、斜切平行四邊形粒子、斜切標籤 */
[data-dir=snow] :is(.tm,.tm-ring){--tm-glow:rgba(47,125,255,.55);--tm-sheen:rgba(47,125,255,.35)}
[data-dir=snow] .tm-ring::before{inset:«-12»;border-radius:0;padding:«5»;background:linear-gradient(120deg,#2f7dff,#bcd6ff,#2f7dff,#2f7dff);background-size:200% 100%;animation:tm-slide 1.8s linear infinite}
[data-dir=snow] .tm-ring::after{inset:«-12»;border-radius:0;box-shadow:0 0 «34» rgba(47,125,255,.45)}
[data-dir=snow] .tm-ring s{display:block;right:«-12»;top:«-32»;width:«110»;height:«14»;background:repeating-linear-gradient(115deg,#2f7dff 0 «14»,transparent 0 «24»)}
[data-dir=snow] .tm-ring i{background:#2f7dff;clip-path:var(--tm-para);width:«30»}
[data-dir=snow] .tm-ring b{background:#2f7dff;color:#fff;border:0;border-radius:0;text-shadow:none;animation:none;padding:«7» «26»;
  clip-path:polygon(«14» 0,100% 0,calc(100% - «14») 100%,0 100%)}
[data-dir=snow] .tm-ring b::before,[data-dir=snow] .tm-ring b::after{content:""}
[data-dir=snow] .tm-b{background:#2f7dff;color:#fff;border:0;border-radius:0;text-shadow:none;animation:none;padding:0 .7em;clip-path:polygon(5px 0,100% 0,calc(100% - 5px) 100%,0 100%)}
[data-dir=snow] ICON{border-radius:0!important;border-color:#2f7dff!important;background:#2a2e36!important;box-shadow:0 0 6px rgba(47,125,255,.6)!important;animation:none}

/* ================================================================ 柔和・奇幻 */
/* 鳴潮：金色細雙線、兩側菱形、緩慢呼吸的光 */
[data-dir=ww] :is(.tm,.tm-ring){--tm-glow:rgba(216,195,137,.5);--tm-sheen:rgba(216,195,137,.3)}
[data-dir=ww] .tm-ring::before{inset:«-12»;border-radius:«4»;padding:«2»;background:#d8c389;animation:none}
[data-dir=ww] .tm-ring::after{inset:«-12»;border-radius:«4»;box-shadow:0 0 «40» rgba(216,195,137,.45),inset 0 0 «30» rgba(216,195,137,.25);animation:tm-breathe 3s ease-in-out infinite}
[data-dir=ww] .tm-ring s{display:block;inset:«-22»;border:«1» solid rgba(216,195,137,.7);border-radius:«6»}
[data-dir=ww] .tm-ring s::before,[data-dir=ww] .tm-ring s::after{content:"";position:absolute;top:50%;width:«18»;height:«18»;background:#d8c389;transform:translate(-50%,-50%) rotate(45deg)}
[data-dir=ww] .tm-ring s::before{left:0}
[data-dir=ww] .tm-ring s::after{left:100%}
[data-dir=ww] .tm-ring i{background:#e9d9a6;clip-path:var(--tm-diamond);width:«18»;animation:tm-twinkle 3s ease-in-out infinite}
[data-dir=ww] .tm-ring b{background:rgba(12,15,20,.88);color:#e3d3a0;border:«1» solid #d8c389;border-radius:0;text-shadow:0 0 «8» rgba(216,195,137,.6);animation:none;
  letter-spacing:.45em;font-family:"Noto Serif TC",serif;font-weight:700}
[data-dir=ww] .tm-ring b::before{content:"◆ ";font-size:.6em;vertical-align:.25em}
[data-dir=ww] .tm-ring b::after{content:" ◆";font-size:.6em;vertical-align:.25em}
[data-dir=ww] .tm-b{background:transparent;color:#d8c389;border:1px solid #d8c389;border-radius:0;text-shadow:0 0 6px rgba(216,195,137,.5);animation:none;font-family:"Noto Serif TC",serif}
[data-dir=ww] ICON{border-width:1px!important;border-color:#d8c389!important;background:#0c0f14!important;box-shadow:0 0 0 3px rgba(12,15,20,.9),0 0 0 4px rgba(216,195,137,.5)!important;animation:none}

/* 星穹鐵道：金色軌道上有彗星光點在繞、白金星芒、白色膠囊標籤 */
[data-dir=hsr] :is(.tm,.tm-ring){--tm-glow:rgba(226,194,126,.55);--tm-sheen:rgba(226,194,126,.35)}
[data-dir=hsr] .tm-ring::before{inset:«-12»;border-radius:«28»;padding:«3»;background:conic-gradient(from var(--tm-ang),rgba(226,194,126,.45) 0 72%,#fff 92%,#e2c27e 100%);animation:tm-spin 3s linear infinite}
[data-dir=hsr] .tm-ring::after{inset:«-12»;border-radius:«28»;box-shadow:0 0 «40» rgba(226,194,126,.4)}
[data-dir=hsr] .tm-ring s{display:block;inset:«-26»;border-radius:«40»;border:«1» dashed rgba(241,239,232,.45)}
[data-dir=hsr] .tm-ring i{background:radial-gradient(circle,#fff 0 15%,#e2c27e 35%,transparent 65%);width:«36»}
[data-dir=hsr] .tm-ring b{background:#f1efe8;color:#0b0d19;border:«2» solid #e2c27e;border-radius:999px;text-shadow:none;animation:none;letter-spacing:.15em}
[data-dir=hsr] .tm-ring b::before{content:"✧ ";color:#b08a3e}
[data-dir=hsr] .tm-ring b::after{content:" ✧";color:#b08a3e}
[data-dir=hsr] .tm-b{background:#f1efe8;color:#0b0d19;border:1px solid #e2c27e;border-radius:999px;text-shadow:none;animation:none}
[data-dir=hsr] ICON{border-radius:50%!important;background:linear-gradient(#0b0d19,#0b0d19) padding-box,conic-gradient(from var(--tm-ang),rgba(226,194,126,.4) 0 70%,#fff 90%,#e2c27e) border-box!important;box-shadow:0 0 8px rgba(226,194,126,.55)!important}

/* 蔚藍檔案：卡片上方浮著黃色光環、粉彩三角、斜面藍按鈕標籤 */
[data-dir=ba] :is(.tm,.tm-ring){--tm-glow:rgba(18,140,251,.5);--tm-sheen:rgba(120,200,255,.45)}
[data-dir=ba] .tm-ring::before{inset:«-12»;border-radius:«12»;padding:«5»;background:linear-gradient(135deg,#7cc8ff,#128cfb,#7cc8ff);animation:none}
[data-dir=ba] .tm-ring::after{inset:«-12»;border-radius:«12»;box-shadow:0 0 «36» rgba(18,140,251,.45)}
[data-dir=ba] .tm-ring s{display:block;z-index:5;right:«-30»;top:«-150»;width:«130»;height:«38»;rotate:-12deg;border:«6» solid #ffd23f;border-radius:50%;
  box-shadow:0 0 «18» #ffd23f,inset 0 0 «10» rgba(255,210,63,.6);animation:tm-float 2s ease-in-out infinite}
[data-dir=ba] .tm-ring i{background:#7cc8ff;clip-path:var(--tm-tri);width:«26»}
[data-dir=ba] .tm-ring i:nth-child(odd){background:#ffd23f}
[data-dir=ba] .tm-ring b{background:linear-gradient(#4fb2ff,#128cfb);color:#fff;border:0;border-radius:«8»;text-shadow:0 «2» 0 rgba(31,54,87,.4);animation:none;
  transform:translateX(-50%) skewX(-10deg);box-shadow:inset 0 «-4» 0 rgba(31,54,87,.25)}
[data-dir=ba] .tm-ring b::before,[data-dir=ba] .tm-ring b::after{content:""}
[data-dir=ba] .tm-b{background:linear-gradient(#4fb2ff,#128cfb);color:#fff;border:0;border-radius:4px;text-shadow:none;animation:none;transform:skewX(-10deg)}
[data-dir=ba] ICON{border-color:#128cfb!important;background:#15151d!important;box-shadow:0 -3px 0 -1px #ffd23f,0 0 6px rgba(18,140,251,.5)!important;animation:none}

/* 重返未來：1999：燙金票根齒孔框、郵戳、橡皮章標籤 */
[data-dir=r1999] :is(.tm,.tm-ring){--tm-glow:rgba(196,88,42,.45);--tm-sheen:rgba(214,178,100,.4)}
[data-dir=r1999] .tm-ring::before{inset:«-14»;border-radius:0;padding:«8»;background:radial-gradient(circle,#e6c26a «3»,#8a6428 «4»,transparent «4.5») 0 0/«12» «12»;animation:none}
[data-dir=r1999] .tm-ring::after{inset:«-14»;border-radius:0;box-shadow:0 0 «30» rgba(214,178,100,.45);animation:tm-breathe 2.6s ease-in-out infinite}
[data-dir=r1999] .tm-ring s{display:block;right:«-44»;top:«-44»;width:«96»;aspect-ratio:1;border-radius:50%;border:«3» solid #c4582a;
  box-shadow:inset 0 0 0 «6» transparent,inset 0 0 0 «8» #c4582a;transform:rotate(-15deg);opacity:.9;background:rgba(235,225,204,.25);z-index:5;top:auto;bottom:«60»}
[data-dir=r1999] .tm-ring s::before{content:"1999";position:absolute;inset:0;display:grid;place-items:center;font:700 «22»/1 "Noto Serif TC",serif;color:#c4582a;letter-spacing:.05em}
[data-dir=r1999] .tm-ring i{display:none}
[data-dir=r1999] .tm-ring b{background:rgba(235,225,204,.95);color:#c4582a;border:«4» double #c4582a;border-radius:«3»;text-shadow:none;animation:none;
  transform:translateX(-50%) rotate(-3deg);font-family:"Noto Serif TC",serif;letter-spacing:.35em}
[data-dir=r1999] .tm-ring b::before,[data-dir=r1999] .tm-ring b::after{content:""}
[data-dir=r1999] .tm-b{background:transparent;color:#c4582a;border:3px double #c4582a;border-radius:2px;text-shadow:none;animation:none;transform:rotate(-3deg);font-family:"Noto Serif TC",serif;line-height:1.2}
[data-dir=r1999] ICON{border-style:dotted!important;border-color:#b08a4a!important;background:#3b2a1e!important;box-shadow:0 0 0 1px #c4582a!important;animation:none}

/* 異環：粉色霓虹框＋青色錯位框會故障閃、黑邊貼紙標籤 */
[data-dir=nte] :is(.tm,.tm-ring){--tm-glow:rgba(255,79,168,.6);--tm-sheen:rgba(255,79,168,.4)}
[data-dir=nte] .tm-ring::before{inset:«-12»;border-radius:«14»;padding:«5»;background:#ff4fa8;animation:none}
[data-dir=nte] .tm-ring::after{inset:«-12»;border-radius:«14»;box-shadow:0 0 «40» rgba(255,79,168,.55),inset 0 0 «30» rgba(255,79,168,.3)}
[data-dir=nte] .tm-ring s{display:block;inset:«-12»;border-radius:«14»;border:«4» solid #3ee6ff;mix-blend-mode:screen;animation:tm-glitch 2.4s steps(1) infinite}
[data-dir=nte] .tm-ring i{background:#ff4fa8;clip-path:var(--tm-star5);width:«30»;animation:tm-pop 1.4s ease-in-out infinite}
[data-dir=nte] .tm-ring i:nth-child(odd){background:#3ee6ff}
[data-dir=nte] .tm-ring b{background:#ff4fa8;color:#fff;border:«4» solid #141026;border-radius:«12»;text-shadow:«2» «2» 0 #141026;animation:none;transform:translateX(-50%) rotate(3deg);
  box-shadow:«5» «5» 0 #3ee6ff}
[data-dir=nte] .tm-ring b::before{content:""}
[data-dir=nte] .tm-ring b::after{content:" ♥"}
[data-dir=nte] .tm-b{background:#ff4fa8;color:#fff;border:1.5px solid #141026;border-radius:6px;text-shadow:1px 1px 0 #141026;animation:none;transform:rotate(2deg);box-shadow:2px 2px 0 #3ee6ff}
[data-dir=nte] ICON{border-color:#ff4fa8!important;background:#141026!important;box-shadow:2px 2px 0 #3ee6ff,0 0 8px rgba(255,79,168,.6)!important;animation:none}
[data-dir=nte] ITEMS{background-image:linear-gradient(105deg,transparent 40%,rgba(255,79,168,.4) 46%,rgba(62,230,255,.4) 54%,transparent 60%)}

/* ================================================================ 稜鏡原創 */
/* 石板・稜彩：粗斜框，稜彩旋轉（預設骨架） */
[data-dir=z2] .tm-ring::before,[data-dir=z2] .tm-ring::after{border-radius:0}
[data-dir=z2] .tm-ring::before{padding:«9»}
[data-dir=z2] .tm-ring b{border-radius:0;transform:translateX(-50%) skewX(-8deg)}
[data-dir=z2] .tm-b{border-radius:0}

/* 石板・螢光綠：方塊框＋黑色硬陰影、方形像素粒子、終端機游標 */
[data-dir=z1] :is(.tm,.tm-ring){--tm-glow:rgba(205,227,28,.5);--tm-sheen:rgba(205,227,28,.35)}
[data-dir=z1] .tm-ring::before{inset:«-14»;border-radius:0;padding:«8»;background:#cde31c;animation:none}
[data-dir=z1] .tm-ring::after{inset:«-14»;border-radius:0;box-shadow:«12» «12» 0 rgba(0,0,0,.85)}
[data-dir=z1] .tm-ring i{background:#cde31c;clip-path:none;width:«16»;animation:tm-blink 1s steps(1) infinite}
[data-dir=z1] .tm-ring b{background:#cde31c;color:#1f1f1f;border:0;border-radius:0;text-shadow:none;animation:none;font-family:var(--font-num);box-shadow:«6» «6» 0 #000}
[data-dir=z1] .tm-ring b::before{content:"> "}
[data-dir=z1] .tm-ring b::after{content:"▮";animation:tm-blink 1s steps(1) infinite}
[data-dir=z1] .tm-b{background:#cde31c;color:#1f1f1f;border:0;border-radius:0;text-shadow:none;animation:none}
[data-dir=z1] ICON{border-radius:0!important;border-color:#cde31c!important;background:#1f1f1f!important;box-shadow:2px 2px 0 #000!important;animation:none}

/* 全像：彩虹流動邊、卡面全像箔光掃過 */
[data-dir=p1] .tm-ring::before{background:linear-gradient(90deg,var(--tm-c),var(--tm-c));background-size:200% 100%;animation:tm-slide 2s linear infinite;padding:«6»}
[data-dir=p1] .tm-ring s{display:block;inset:0;border-radius:«16»;background-image:linear-gradient(115deg,transparent 30%,rgba(255,255,255,.28) 44%,rgba(150,220,255,.25) 50%,rgba(255,170,230,.2) 56%,transparent 70%);
  background-size:250% 100%;background-repeat:no-repeat;animation:tm-sweep 3s ease-in-out infinite}
[data-dir=p1] .tm-b{animation:tm-flow 1.4s linear infinite}

/* 珠光：珍珠粉彩流光、泡泡往上飄、珍珠膠囊標籤 */
[data-dir=p2] :is(.tm,.tm-ring){--tm-glow:rgba(255,190,215,.6);--tm-sheen:rgba(255,255,255,.7)}
[data-dir=p2] .tm-ring::before{inset:«-12»;border-radius:«28»;padding:«6»;background:linear-gradient(120deg,#ffd1dc,#bfefff,#e2c7ff,#fff,#ffd1dc);background-size:300% 100%;animation:tm-slide 4s linear infinite}
[data-dir=p2] .tm-ring::after{inset:«-12»;border-radius:«28»;box-shadow:0 0 «40» rgba(255,209,220,.6),inset 0 0 «30» rgba(191,239,255,.4)}
[data-dir=p2] .tm-ring i{width:«26»;clip-path:circle(50%);background:radial-gradient(circle at 35% 30%,#fff 0 20%,rgba(255,230,240,.75) 45%,rgba(220,240,255,.65) 68%,#fff 72%,transparent 75%);animation:tm-rise 3s ease-out infinite}
[data-dir=p2] .tm-ring i:nth-child(n+2){top:95%}
[data-dir=p2] .tm-ring i:nth-child(2){left:10%}[data-dir=p2] .tm-ring i:nth-child(3){left:35%}[data-dir=p2] .tm-ring i:nth-child(4){left:58%}
[data-dir=p2] .tm-ring i:nth-child(5){left:80%}[data-dir=p2] .tm-ring i:nth-child(6){left:22%}[data-dir=p2] .tm-ring i:nth-child(7){left:92%}
[data-dir=p2] .tm-ring b{background:linear-gradient(120deg,#fff,#ffe6ee,#e6f7ff,#f3eaff);color:#7a4f8f;border:«2» solid #fff;border-radius:999px;text-shadow:none;animation:none;
  box-shadow:0 «4» «16» rgba(226,199,255,.6)}
[data-dir=p2] .tm-ring b::before{content:"❀ ";color:#ff9fbf}
[data-dir=p2] .tm-ring b::after{content:" ❀";color:#8fd8f5}
[data-dir=p2] .tm-b{background:linear-gradient(120deg,#fff,#ffe6ee,#e6f7ff);color:#8a4f9f;border:1px solid #e2c7ff;border-radius:999px;text-shadow:none;animation:none}
[data-dir=p2] ICON{background:linear-gradient(#15151d,#15151d) padding-box,linear-gradient(120deg,#ffd1dc,#bfefff,#e2c7ff) border-box!important;box-shadow:0 0 8px rgba(226,199,255,.8)!important;animation:none}

/* 切面：三色錯位框（色散）、水晶菱形、六角切面標籤 */
[data-dir=p3] :is(.tm,.tm-ring){--tm-glow:rgba(159,232,255,.5)}
[data-dir=p3] .tm-ring::before{inset:«-12»;border-radius:0;padding:«6»;background:#5fe0ff;animation:tm-disperse 2.4s ease-in-out infinite}
[data-dir=p3] .tm-ring s{display:block;inset:«-12»;border:«6» solid #ff6fcf;mix-blend-mode:screen;animation:tm-disperse 2.4s ease-in-out infinite reverse}
[data-dir=p3] .tm-ring::after{inset:«-18»;border-radius:0;border:«3» solid #ffc95c;box-shadow:0 0 «40» rgba(215,168,255,.55)}
[data-dir=p3] .tm-ring i{background:linear-gradient(135deg,#fff,#9fe8ff 40%,#d7a8ff 70%,#ffd89b);clip-path:var(--tm-diamond);width:«30»}
[data-dir=p3] .tm-ring b{background:linear-gradient(120deg,#ffd89b,#9fe8ff,#d7a8ff);color:#1a1a2a;border:0;border-radius:0;text-shadow:none;animation:none;padding:«8» «30»;
  clip-path:polygon(«14» 0,calc(100% - «14») 0,100% 50%,calc(100% - «14») 100%,«14» 100%,0 50%)}
[data-dir=p3] .tm-ring b::before,[data-dir=p3] .tm-ring b::after{content:""}
[data-dir=p3] .tm-b{background:linear-gradient(120deg,#ffd89b,#9fe8ff,#d7a8ff);color:#1a1a2a;border:0;border-radius:0;text-shadow:none;animation:none;padding:0 .7em;
  clip-path:polygon(5px 0,calc(100% - 5px) 0,100% 50%,calc(100% - 5px) 100%,5px 100%,0 50%)}
[data-dir=p3] ICON{border-color:#9fe8ff!important;background:#15151d!important;box-shadow:-2px 0 0 #ff9bd8,2px 0 0 #ffd89b!important;animation:none}

/* 稜鏡（石墨）：安靜的金紫細線、少量光點、細框標籤 */
[data-dir=b] :is(.tm,.tm-ring){--tm-glow:rgba(231,181,74,.35)}
[data-dir=b] .tm-ring::before{inset:«-10»;border-radius:«16»;padding:«3»;background:linear-gradient(135deg,#e7b54a,#c6a8ff,#e7b54a);animation:none}
[data-dir=b] .tm-ring::after{inset:«-10»;border-radius:«16»;box-shadow:0 0 «30» rgba(231,181,74,.3);animation:tm-breathe 4s ease-in-out infinite}
[data-dir=b] .tm-ring i{width:«14»;clip-path:circle(50%);background:#f3dfa6;animation-duration:3.2s}
[data-dir=b] .tm-ring i:nth-child(n+5){display:none}
[data-dir=b] .tm-ring b{background:rgba(20,20,22,.85);color:#e7b54a;border:«1» solid #e7b54a;border-radius:999px;text-shadow:none;animation:none;letter-spacing:.35em;font-weight:700}
[data-dir=b] .tm-ring b::before,[data-dir=b] .tm-ring b::after{content:""}
[data-dir=b] .tm-b{background:transparent;color:#b8862a;border:1px solid #e7b54a;border-radius:999px;text-shadow:none;animation:none}
[data-dir=b] ICON{border-width:1.5px!important;background:linear-gradient(#15151d,#15151d) padding-box,linear-gradient(135deg,#e7b54a,#c6a8ff) border-box!important;box-shadow:none!important;animation:none}
[data-dir=b] ITEMS{background-image:none;animation:none;box-shadow:inset 2px 0 0 #e7b54a}

/* 鍛金：鍛造金屬斜角框、火星往上噴、浮雕金牌標籤 */
[data-dir=a] :is(.tm,.tm-ring){--tm-glow:rgba(200,163,90,.55);--tm-sheen:rgba(243,223,166,.4)}
[data-dir=a] .tm-ring::before{inset:«-14»;border-radius:«6»;padding:«9»;background:linear-gradient(135deg,#f3dfa6,#c8a35a 25%,#7a5a22 45%,#c8a35a 60%,#f3dfa6 75%,#c8a35a);background-size:200% 200%;animation:tm-slide 5s linear infinite}
[data-dir=a] .tm-ring::after{inset:«-14»;border-radius:«6»;box-shadow:0 0 «40» rgba(255,140,40,.4),inset 0 0 0 «2» rgba(0,0,0,.4)}
[data-dir=a] .tm-ring i{width:«10»;clip-path:circle(50%);background:radial-gradient(circle,#fff3c0,#ffa630 60%,#c0501a);animation:tm-rise 1.6s ease-out infinite}
[data-dir=a] .tm-ring i:nth-child(n+2){top:98%}
[data-dir=a] .tm-ring i:nth-child(2){left:8%}[data-dir=a] .tm-ring i:nth-child(3){left:26%;animation-delay:-.4s}[data-dir=a] .tm-ring i:nth-child(4){left:50%}
[data-dir=a] .tm-ring i:nth-child(5){left:72%;animation-delay:-.9s}[data-dir=a] .tm-ring i:nth-child(6){left:90%;animation-delay:-.3s}[data-dir=a] .tm-ring i:nth-child(7){left:38%;animation-delay:-1.2s}
[data-dir=a] .tm-ring b{background:linear-gradient(#f3dfa6,#c8a35a 55%,#8a6a2a);color:#1a1206;border:«1» solid #6a4a1a;border-radius:«3»;text-shadow:0 «1» 0 rgba(255,255,255,.5);animation:none;
  font-family:"Noto Serif TC",serif;box-shadow:0 «3» «10» rgba(0,0,0,.5)}
[data-dir=a] .tm-ring b::before{content:"◈ "}
[data-dir=a] .tm-ring b::after{content:" ◈"}
[data-dir=a] .tm-b{background:linear-gradient(#f3dfa6,#c8a35a 55%,#8a6a2a);color:#1a1206;border:1px solid #6a4a1a;border-radius:3px;text-shadow:0 1px 0 rgba(255,255,255,.4);animation:none}
[data-dir=a] ICON{border-width:2px!important;background:linear-gradient(#0f161d,#0f161d) padding-box,linear-gradient(135deg,#f3dfa6,#c8a35a,#7a5a22) border-box!important;box-shadow:0 0 6px rgba(255,140,40,.45)!important;animation:none}

/* 戰報：紅色麥克筆圈框＋黑墨框、「號外」橡皮章蓋下去 */
[data-dir=c] :is(.tm,.tm-ring){--tm-glow:rgba(210,58,41,.3);--tm-sheen:rgba(210,58,41,.25)}
[data-dir=c] .tm-ring::before{inset:«-14»;border-radius:«10»;padding:«6»;background:#d23a29;transform:rotate(-1.5deg);animation:none}
[data-dir=c] .tm-ring::after{display:none}
[data-dir=c] .tm-ring s{display:block;inset:«-24»;border:«3» solid #17130e;transform:rotate(1deg)}
[data-dir=c] .tm-ring i{display:none}
[data-dir=c] .tm-ring b{background:rgba(241,236,226,.96);color:#d23a29;border:«4» solid #d23a29;border-radius:«4»;text-shadow:none;letter-spacing:.2em;
  animation:tm-stamp 2.6s ease-out infinite;transform:translateX(-50%) rotate(-6deg)}
[data-dir=c] .tm-ring b::before{content:"號外・"}
[data-dir=c] .tm-ring b::after{content:""}
[data-dir=c] .tm-b{background:transparent;color:#d23a29;border:1.5px solid #d23a29;border-radius:2px;text-shadow:none;animation:none;transform:rotate(-4deg)}
[data-dir=c] ICON{border-radius:0!important;border-color:#d23a29!important;background:#17130e!important;box-shadow:none!important;animation:none}
[data-dir=c] ITEMS{background-image:linear-gradient(transparent 82%,rgba(210,58,41,.35) 82%);background-size:100% 100%;background-position:0 0;animation:none}

@media (prefers-reduced-motion:reduce){.tm,.tm *,.tm-b,.tm-b::after,.tm-ring,.tm-ring *,.tm-ring::before,.tm-ring::after,.tm-ring s::before{animation:none!important}}
"""


def build() -> str:
    s = CSS
    s = s.replace("BRK_STRINOVA", brackets("#fff", "«54»", "«7»") + ";")
    s = s.replace("BRK_GF2", brackets("#f07320", "«46»", "«5»") + ";")
    s = s.replace("NOMASK", NOMASK).replace("FRAME", FRAME).replace("ITEMS", ITEMS).replace("ICON", ICON)
    s = s.replace(";;", ";")
    s = re.sub(r"«(-?[\d.]+)»", lambda m: f"calc(var(--px)*{m.group(1)})", s)
    return s


if __name__ == "__main__":
    OUT.write_text(build(), encoding="utf-8", newline="\n")
    print(f"寫入 {OUT}（{OUT.stat().st_size:,} bytes）")
