// 風格特效：需要 DOM 配合的效果（CSS 做不到的部分）。
// 風格在 .prod 上設定 CSS 變數即可啟用：
//   --fx-chars: 1   把標題文字拆成一字一個 <span class="ch">（可用 .ch:nth-child(...) 做剪報拼貼字等效果）
//                   每個字另有 data-i（第幾個字）、data-c（字本身，可給 ::before/::after 用 attr(data-c)）
(() => {
  const TARGETS = ".brand, .sec-h b, .ttl, .side .hd .t, .pop-h > span, .grp, .co .v, .co .tier, .mini .lbl, .lead .big .v, [data-fx]";
  let queued = false;

  function enabled(el) {
    const host = el.closest(".prod");
    return host && getComputedStyle(host).getPropertyValue("--fx-chars").trim() === "1";
  }
  function split(el) {
    if (el.dataset.fxd === el.textContent) return;
    const walk = n => {
      if (n.nodeType === 3) {
        const frag = document.createDocumentFragment();
        [...n.textContent].forEach(c => {
          if (/\s/.test(c)) { frag.appendChild(document.createTextNode(c)); return; }
          const s = document.createElement("span");
          s.className = "ch"; s.textContent = c; s.dataset.c = c;
          frag.appendChild(s);
        });
        n.replaceWith(frag);
      } else if (n.nodeType === 1 && !n.classList.contains("ch")) {
        [...n.childNodes].forEach(walk);
      }
    };
    [...el.childNodes].forEach(walk);
    el.querySelectorAll(".ch").forEach((s, i) => { s.dataset.i = i; });
    el.dataset.fxd = el.textContent;
  }
  function run() {
    queued = false;
    document.querySelectorAll(TARGETS).forEach(el => { if (enabled(el)) split(el); });
  }
  function queue() { if (!queued) { queued = true; requestAnimationFrame(run); } }
  new MutationObserver(queue).observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ["data-dir"] });
  document.addEventListener("DOMContentLoaded", queue);
})();
