# 稜鏡 Prism

英雄聯盟「海克斯大亂鬥」（ARAM: Mayhem）的輔助程式，Windows 專用，介面為繁體中文。

- **海克斯參考浮層**：三選一時，在每張卡片上方顯示這隻英雄的組合標籤（神級、強力、陷阱…）或同稀有度的選取率；右側列出同稀有度的熱門海克斯。
- **海克斯辨識**：截圖＋OCR 讀出選項，從滑鼠點擊推斷選了哪一個；讀不出來時可在主視窗手動補登，程式會記住讀錯的字。
- **近期戰績**：組隊房間的旗幟上、選角時每位隊友那一列、遊戲載入畫面的每張卡片上，顯示這個人最近 20 場的勝負與 KDA（名字被客戶端隱藏的玩家不查）。
- **Discord 狀態**：英雄、已選海克斯、戰績、裝備（可選：把海克斯拼成一張大圖）。
- **主視窗**：對局資訊、英雄的組合參考、海克斯圖鑑、自己的戰績統計（遊戲中可點同場任何人看他最近的對戰）；24 種介面風格（16 種向二次元遊戲介面致敬＋8 種原創），每種風格的卡片與數據版面都有各自的設計，滑過即預覽。

> **非官方工具**：稜鏡不是 Riot Games 的產品，未獲 Riot Games 認可，不代表 Riot Games 或任何參與製作、管理英雄聯盟者的觀點。英雄聯盟是 Riot Games, Inc. 的商標或註冊商標。
>
> 介面風格只用 CSS 模仿各遊戲的設計語彙（致敬、非官方），不含任何遊戲素材。

## 安全與規範

- **不顯示勝率**。Riot 開發者政策：「產品不得顯示海克斯或競技場模式裝備的勝率，適用於所有網站、應用程式與浮層。」稜鏡只顯示選取率與社群整理的組合標籤，標示為「參考」。
- **不做任何自動操作**：只截圖、讀滑鼠按鍵狀態；不讀遊戲記憶體、不注入、不送鍵盤滑鼠輸入。
- 英雄聯盟客戶端的本機 API（LCU）**只用 GET**；連線資訊從安裝資料夾的 `lockfile` 讀取。
- 本機介面伺服器只綁 `127.0.0.1`。
- 不上傳任何資料；對外連線只有下載下面列的公開資料與圖示，以及（選用）Discord。
- 遊戲請設為「無邊框視窗」，截圖才讀得到畫面。

## 資料來源

| 來源 | 用途 | 授權 |
|---|---|---|
| [arammayhem.com](https://arammayhem.com/data/) | 英雄與海克斯選取率、英雄×海克斯組合 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) — Data: arammayhem.com |
| [Riot Data Dragon](https://developer.riotgames.com/docs/lol#data-dragon) | 英雄、裝備名稱與圖示 | Riot Games 公開資料 |
| [CommunityDragon](https://www.communitydragon.org/) | 海克斯名稱（繁中／簡中）、稀有度、圖示、大亂鬥海克斯清單 | 社群維護的遊戲檔案鏡像 |

第一次啟動時下載資料（不到 1 MB，幾秒鐘），之後每 6 小時檢查一次更新，存在 `prism/userdata/data/`。
選取率是 arammayhem.com 的有限樣本，不是全球資料。

## 下載（不用裝 Python）

1. 到右邊的 [Releases](../../releases) 下載最新的（舊版本也都留著，可以自己選） `Prism-<版本>-win64.zip`（約 250 MB）。
2. 解壓到任何資料夾，執行裡面的 `Prism.exe`。系統匣會出現稜鏡圖示，點兩下開主視窗。
3. 程式沒有數位簽章，第一次開可能跳出 Windows SmartScreen：點「其他資訊」→「仍要執行」。

設定、下載的資料、戰績快取存在 `%LOCALAPPDATA%\Prism`；更新時把新版解壓覆蓋舊資料夾即可，設定會保留。

## 從原始碼執行

需要 Python 3.12 與 [uv](https://docs.astral.sh/uv/)。

```bash
cd prism
uv venv --python 3.12 .venv
uv pip install --python .venv -r requirements.txt
.venv/Scripts/pythonw.exe app.py            # 正式執行（系統匣圖示）
.venv/Scripts/python.exe app.py --mock offers --server-only   # 假資料預覽：offers / ingame / champselect / offline / demo4 / unknown
```

### Discord 狀態（選用）

預設就會顯示「正在玩 海克斯大亂鬥」，可在主視窗設定裡關掉。想換成自己的 Discord 應用程式：

1. 在 [Discord Developer Portal](https://discord.com/developers/applications) 建一個應用程式，名稱會顯示成「正在玩 ○○」。
2. 把 Application ID 填進設定檔的 `discordClientId`（exe 版：`%LOCALAPPDATA%\Prism\settings.json`；原始碼版：`prism/userdata/settings.json`）。
3. 想讓大圖顯示 4 個海克斯的拼圖：拼好的圖存在使用者資料夾的 `rp_public/`，需要用公開網址提供給 Discord，例如 Tailscale Funnel：
   `tailscale funnel --bg --https 10000 <完整路徑>\prism\userdata\rp_public`，再把網址填進 `discordImageBase`。不設定就只顯示英雄頭像。

## 目錄

| 路徑 | 內容 |
|---|---|
| `prism/app.py` | 進入點（PySide6 視窗＋系統匣＋浮層） |
| `prism/prism/` | 後端：遊戲狀態、海克斯辨識、參考資訊、Discord、本機伺服器 |
| `prism/ui/` | 介面（HTML/CSS/JS）；`themes.json` 是風格清單，`skins/` 是各遊戲風格 |
| `prism/tools/` | 建置與測試：`build_exe.py`（打包 exe）、`build_themes.py`、`build_skins.py`、`build_rs_css.py`、`make_previews.py`、`test_augments.py`、`measure.ps1` |
| `design/` | 原創風格的樣式（`build_themes.py` 從這裡產生 `ui/themes.css`） |

## 測試

```bash
cd prism
.venv/Scripts/python.exe tools/test_augments.py
```

公開 repo 只附作者自己的遊戲截圖；第三方截圖沒有轉發授權，所以不在 repo 裡，相關測試會自動略過。

## 改風格

1. 原創風格：改 `design/` 的樣式 → `python tools/build_themes.py`
2. 遊戲風格：改 `prism/ui/skins/<id>.css`（規範見 `prism/ui/skins/README.md`）→ `python tools/build_skins.py`
3. 開兩個假資料伺服器（offers、ingame），再執行 `python tools/make_previews.py` 更新選單預覽圖
4. 工作台：`http://127.0.0.1:47815/dev.html?theme=<id>&b=47816`

## 授權

程式碼以 MIT 授權釋出（見 `LICENSE`）。資料與圖示的授權屬於上面列出的各來源。
