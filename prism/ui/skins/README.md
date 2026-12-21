# 遊戲風格皮膚（skins）製作規範

稜鏡 Prism 是英雄聯盟「海克斯大亂鬥」的輔助程式（本機 PySide6 視窗＋HTML 介面）。使用者要求：
**「切換完風格後，要讓我感受得出這個風格就是那個遊戲的，要還原遊戲的設計感與風格，仔細一點做。」**
所以每個皮膚都要讓人一眼認出是哪款遊戲：配色、字體、形狀、線條、材質、選中狀態、數字樣式、裝飾元素都要對。
所有文字一律繁體中文（裝飾用的英文標籤可以，例如 BEST PICK）。

## 檔案
- 專案根目錄：`prism/`
- 每個皮膚只寫一個檔：`ui/skins/<id>.css`。寫完執行 `.venv/Scripts/python.exe tools/build_skins.py`，它會把所有 `ui/skins/*.css` 合併成 `ui/games.css`（主視窗與浮層都會載入）。
- **不要改** 其他檔案（HTML、JS、`app.css`、`themes.css`、`themes.json`）。若需要改結構，寫在回報裡。
- 參考圖：`design/二遊介面參考/img/NN_<id>.jpg`（每款挑好的 3 張）、`design/二遊介面參考/refs/<id>/`（更多，混有不相關的圖）。可以再上網找該遊戲的介面截圖（web_search、瀏覽器）。

## 範圍規則
- 所有選擇器都要以 `[data-dir=<id>]` 開頭（`<body data-dir=...>`）。
- Token 寫在 `[data-dir=<id>] .prod{ ... }`：
  `--bg --panel --panel2 --line --line2 --ink --mute --accent --accent-ink --good --bad --gold --silver --prism --font-body --font-num --font-disp`
  （`--silver/--gold/--prism` 是海克斯稀有度顏色，三者要分得出來）
- 主視窗外框變數寫在 `[data-dir=<id>] .shell{ --fill --fill-ink --rad --rad-s --edge --sec-gap --card }`。
- 不能用 `@import`；字型只能用 `ui/fonts.css` 裡列出的字族（Noto Sans TC / Noto Serif TC / JetBrains Mono / Barlow Condensed / Montserrat / Outfit / Anton / Bebas Neue / Oswald / Teko / Rajdhani / Chakra Petch / Oxanium / Saira Condensed / Exo 2 / Cinzel / Playfair Display / Special Elite / Courier Prime / Rubik / Chiron GoRound TC（繁中圓體）/ Cactus Classical Serif（繁中古典明體）/ LXGW WenKai TC（繁中楷體）/ Russo One / Archivo Black / Barlow / Titillium Web / Orbitron / Bungee / Dela Gothic One / M PLUS 1p / Zen Dots）。英文字體沒有中文字，記得在後面接中文字體。
- 不能用外部圖片或遊戲素材／Logo。花紋、網點、刮痕、紙紋等用 CSS 漸層或 inline SVG data URI 做。
- 可選特效：在 `.prod` 設 `--fx-chars:1`，`ui/skins.js` 會把標題類文字拆成一字一個 `<span class="ch" data-i="0" data-c="字">`，可用 `.ch:nth-child(...)` 做剪報拼貼字等（只影響 `.brand, .sec-h b, .ttl, .side .hd .t, .pop-h > span, .grp, .co .v, .co .tier, .mini .lbl, .lead .big .v`）。
- 可用 `::before/::after` 加裝飾（英文小標、斜條、角標、星芒…），但不能蓋住資訊。

## 要做的四個畫面（都要做到）
1. **主視窗**（`ui/main.html`，420×760 實際像素）：頂列 `.top`（`.mark .brand .patch .ibtn`）、分頁 `.strip .seg button[aria-selected]`、狀態 `.state .lamp`、主角卡 `.lead`（`.face .ttl .info .big .v .k .gold-v .grade`）、段落 `.part .sec-h b .r`、海克斯 `.slots .aug .ic .t .aug.empty`、裝備 `.gear .s`、下一件 `.upnext .meter i .gap`、英雄頁 `.crumb .rows .rw .g .w .combo .path .ar .keys span.Q/.R .blog .search .cg`、選角 `.bench .b .b.up .note`、空狀態 `.empty-st .glyph .fact`、底列 `.foot .sw[aria-checked]`、彈出選單 `.pop .pop-h .grp .th .row-sw`。版面規則在 `ui/app.css`（先讀它；檔尾有 8 個原創風格的「材質」寫法可參考）。
2. **選海克斯時的卡片結論**（`ui/overlay.html`，疊在遊戲上）：`.co`（`.tier .k .v .rank .delta.up/.down .pick-tag`）、推薦的 `.co.best`、推薦卡外框 `.card-ring.best`。尺寸一律用 `calc(var(--px)*N)`。
3. **右側排名**：`.side`（`.hd img .t .s`、`.tabs span.on`、`.filter .chip.on`、`.list .li img .n small .w`、`.li.offer`、`.li.gone`、`.li .tag`、`.ft`）。
4. **對局中小浮窗**：`.mini`（`.sec .lbl .augs img/.empty .next img b .bar i`）。
基本樣式在 `ui/themes.css` 第 33–141 行（未加 `[data-dir]` 的部分），先讀。浮層疊在遊戲畫面上，**一定要清楚好讀**（面板夠不透明、對比夠）。

## 測試
伺服器（假資料）已在跑：`http://127.0.0.1:47815`（選海克斯中）與 `http://127.0.0.1:47816`（一般對局）。若沒回應，自己開：
`cd prism && .venv/Scripts/python.exe app.py --mock offers --server-only`（會自動找下一個空 port）。
- 工作台（四個畫面一次看）：`http://127.0.0.1:47815/dev.html?theme=<id>&b=47816`，瀏覽器視窗設 1650×790。
- 看細節：`http://127.0.0.1:47815/main.html?theme=<id>`（420×760）、`main.html?theme=<id>&page=guide`、`overlay.html?theme=<id>&demo=1`（1280×800）、`http://127.0.0.1:47816/overlay.html?theme=<id>&demo=1`。
- `?theme=` 只影響該頁，不會改到使用者設定。**不要** POST `/api/settings`。
- 瀏覽器用 browser_exec，並一律帶 `session` 參數（每個人用自己的名字，避免互搶分頁）。用 `cdp("Emulation.setDeviceMetricsOverride", width=..., height=..., deviceScaleFactor=1, mobile=False)` 設尺寸。
- 每款至少來回兩輪：截圖 → 跟參考圖比 → 改。最後用 `ui/dev.html?theme=<id>` 截一張工作台圖確認。

## 回報（每款）
- 抓到的 4–6 個招牌特徵，以及怎麼實作
- 選單色點用的 3 個 hex 色
- 一句繁中短描述（14 字內）
- 最終截圖路徑；已知不足
