// 共用：連線到本機伺服器、主題（只載入目前風格的樣式與字型）、格式化
const Prism = (() => {
  const listeners = [];
  let view = null;
  // 網址帶 ?theme=xxx 時固定用該風格（預覽圖與測試用，不會改到設定）
  const forced = new URLSearchParams(location.search).get("theme");
  // 頁面一開始的風格資源由伺服器直接寫進 <head>；之後換風格（或主視窗滑過預覽）才動態補載
  let assets = null;
  const assetsReady = fetch("theme_assets.json").then(r => r.json()).then(j => { assets = j; }).catch(() => { assets = {}; });
  function addLink(key, href) {
    if (!href || document.querySelector(`link[data-theme-asset="${key}"]`)) return;
    const l = document.createElement("link");
    l.rel = "stylesheet"; l.href = href; l.dataset.themeAsset = key;
    document.head.appendChild(l);
  }
  async function ensureTheme(id) {
    if (!id) return;
    if (!assets) await assetsReady;
    const a = assets[id] || {};
    addLink("fonts:" + id, a.fonts);
    addLink("css:" + id, a.css);
  }
  function setTheme(id) {
    ensureTheme(id);
    if (document.body.dataset.dir !== id) document.body.dataset.dir = id;
  }
  function connect(scope) {
    const es = new EventSource("/api/events" + (scope ? "?scope=" + scope : ""));
    es.onmessage = e => { view = JSON.parse(e.data); applyTheme(view); listeners.forEach(f => f(view)); };
    es.onerror = () => { es.close(); setTimeout(() => connect(scope), 1500); };
  }
  function applyTheme(v) {
    if (v && v.settings) document.body.classList.toggle("no-motion", v.settings.motion === false);
    if (window.PRISM_MANUAL_THEME) return;   // 主視窗自己管（有滑過預覽）
    const t = forced || (v && v.settings && v.settings.theme);
    if (t) setTheme(t);
  }
  async function set(patch) {
    const r = await fetch("/api/settings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(patch) });
    return r.json();
  }
  const get = p => fetch(p).then(r => r.ok ? r.json() : null);
  const pct = v => v == null ? "–" : (v * 100).toFixed(1) + "%";
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const num = n => Number(n || 0).toLocaleString("en-US");
  // 「質變」類海克斯（質變：金級／稜鏡／大混亂）：加上 tm 類別給特效用，名稱前綴換成徽章
  const isTm = a => !!a && /^質變/.test(a.name || "");
  const tm = a => isTm(a) ? ` tm tm-${/金/.test(a.name) ? "gold" : /混亂/.test(a.name) ? "chaos" : "prism"}` : "";
  const an = a => isTm(a) ? `<i class="tm-b">質變</i>${esc(a.name.replace(/^質變[：:]\s*/, ""))}` : esc(a && a.name);
  const clock = t => { t = Math.max(0, Math.floor(t || 0)); return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`; };
  // 其他玩家的近期戰績卡片（載入畫面、客戶端選角／房間共用）。外觀每個風格各一套：ui/rs.css（tools/build_rs_css.py 產生）
  const rsCard = (p, o = {}) => {
    const s = p.stats, fx = `<s class="rs-fx" aria-hidden="true"><i></i><i></i></s>`;
    const who = o.who ? `<div class="rs-who"><span>${esc(p.name)}</span></div>` : "";
    let body;
    if (!s) body = `<div class="rs-msg">${o.short ? "讀取中…" : "讀取戰績中…"}</div>`;
    else if (s.error) body = `<div class="rs-msg">查不到戰績</div>`;
    else if (!s.n) body = `<div class="rs-msg">近期沒有對戰紀錄</div>`;
    else {
      const wr = Math.round(s.wr * 100), lvl = wr >= 55 ? "rs-hi" : wr < 45 ? "rs-lo" : "rs-mid";
      const st = s.streak >= 2 ? `<span class="rs-tag rs-up">${s.streak}<em>連勝</em></span>` : s.streak <= -2 ? `<span class="rs-tag rs-down">${-s.streak}<em>連敗</em></span>` : "";
      const c = s.champ, champ = p.champion;
      const ch = !o.champ || !c ? "" : c.n ? `${esc(champ && champ.name || "這隻")} <b class="num">${c.n}</b> 場 <b class="num">${c.wins}</b> 勝` : `第一次玩${esc(champ && champ.name || "這隻")}`;
      const scope = s.scope === "same" ? `近 ${s.n} 場${o.short ? "" : "大亂鬥"}` : `近 ${s.n} 場・全模式`;
      body = `<div class="rs-top"><div class="rs-big"><span class="rs-lab">勝率</span><b class="rs-wr num ${lvl}">${wr}<small>%</small></b></div>
        <div class="rs-rec"><div><b class="num">${s.wins}</b><span>勝</span><b class="num">${s.n - s.wins}</b><span>敗</span></div><small>${scope}</small></div>${st}</div>
        <div class="rs-dots">${s.recent.map(w => `<i class="${w ? "rs-w" : "rs-l"}"></i>`).join("")}</div>
        <div class="rs-ft"><span><em>KDA</em> <b class="num">${s.kda.join(" / ")}</b></span>${ch ? `<span>${ch}</span>` : ""}</div>`;
    }
    return fx + who + body;
  };

  return { on: f => listeners.push(f), connect, set, get, pct, esc, num, clock, tm, an, rsCard, forced, ensureTheme, setTheme, get view() { return view; } };
})();
