"""稜鏡 — 海克斯大亂鬥助手（推薦浮層＋海克斯辨識＋Discord 狀態）。

    pythonw app.py                 一般啟動（主視窗＋遊戲浮層＋系統匣）
    python  app.py --mock offers   用假資料預覽（offers / ingame / champselect / offline）
    python  app.py --server-only   只開本機伺服器（用瀏覽器看 http://127.0.0.1:47815/）
    python  app.py --hidden        啟動時不顯示主視窗（開機自動啟動用）
"""
from __future__ import annotations

import os

# numpy 的 OpenBLAS 預設每個 CPU 執行緒預留一塊記憶體（28 執行緒＝約 740 MB 的認可記憶體）；
# 稜鏡不做大型矩陣運算，用 1 條就好。必須在 import numpy 之前設定。
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import ctypes
import logging
import sys
import time
from ctypes import wintypes
from logging.handlers import RotatingFileHandler

from prism.paths import LOG, ROOT

user32 = ctypes.windll.user32
GAME_TITLE = "League of Legends (TM) Client"


def setup_logging(verbose: bool) -> None:
    handlers = [RotatingFileHandler(LOG, maxBytes=2_000_000, backupCount=2, encoding="utf-8")]
    if verbose or sys.stdout:
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s", handlers=handlers)


def single_instance() -> bool:
    ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\Prism.lol-tools")
    return ctypes.windll.kernel32.GetLastError() != 183   # ERROR_ALREADY_EXISTS


def start_engine(mock: str | None):
    from prism.data import DATASET, start_updater
    from prism.hub import Hub
    from prism.settings import SETTINGS_STORE

    if not DATASET.load():
        # 第一次啟動：先把公開資料下載好（約 5 MB，幾秒鐘）；之後由背景每 6 小時檢查更新
        try:
            DATASET.update()
        except Exception:
            logging.exception("第一次下載資料失敗，會在背景重試")

    if not mock:              # 測試用的假資料伺服器可能同時開好幾個，不要一起下載資料
        start_updater()

    tracker = None
    if not mock:
        from prism.augments import AugmentTracker
        tracker = AugmentTracker()
        tracker.external_feed = True
        tracker.start()
    if not mock:
        from prism.augments import lower_priority
        lower_priority()        # 遊戲優先：稜鏡整個程式用「低於一般」優先權
    hub = Hub(tracker=tracker, mock=mock)
    if not mock:
        from prism.discord_rpc import DiscordPresence
        hub.discord = DiscordPresence(SETTINGS_STORE.get("discordClientId"), lambda: hub.view,
                                      lambda: SETTINGS_STORE.get("discord"),
                                      lambda: SETTINGS_STORE.get("discordImageBase"))
        hub.discord.start()
    hub.start()
    from prism.server import serve
    return hub, serve(hub)


def game_rect(need_front: bool = True):
    """遊戲視窗的客戶區，實際像素。平常要在前景才算；載入畫面時視窗還沒拿到前景也算（need_front=False）。"""
    hwnd = user32.FindWindowW(None, GAME_TITLE)
    if not hwnd or user32.IsIconic(hwnd) or not user32.IsWindowVisible(hwnd):
        return None
    if need_front and user32.GetForegroundWindow() != hwnd:
        return None
    rc = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rc))
    pt = wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    return pt.x, pt.y, rc.right, rc.bottom


def client_rect():
    """英雄聯盟客戶端（大廳／選角那個視窗）在前景時的客戶區，實際像素。"""
    hwnd = user32.FindWindowW("RCLIENT", None)
    if not hwnd or user32.IsIconic(hwnd) or not user32.IsWindowVisible(hwnd) or user32.GetForegroundWindow() != hwnd:
        return None
    rc = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rc))
    pt = wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    return pt.x, pt.y, rc.right, rc.bottom


def run_gui(port: int, hidden: bool, demo_overlay: bool, hub=None) -> int:
    from PySide6.QtCore import QRect, Qt, QTimer, QUrl
    from PySide6.QtGui import QAction, QColor, QGuiApplication, QIcon, QPainter, QPixmap, QPolygonF
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWidgets import QApplication, QMainWindow, QMenu, QSystemTrayIcon, QWidget
    from PySide6.QtCore import QPointF

    app = QApplication(sys.argv)
    app.setApplicationName("稜鏡")
    app.setQuitOnLastWindowClosed(False)

    # 圖示：六角稜鏡
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("#d7a8ff"))
    p.setPen(Qt.NoPen)
    p.drawPolygon(QPolygonF([QPointF(32, 2), QPointF(60, 17), QPointF(60, 47), QPointF(32, 62), QPointF(4, 47), QPointF(4, 17)]))
    p.end()
    icon = QIcon(pm)
    app.setWindowIcon(icon)
    base = f"http://127.0.0.1:{port}/"

    # 固定的瀏覽器設定檔：字型、圖示存在硬碟快取（userdata/web），下次開不用重新下載。
    # （Qt 預設的設定檔是「無痕」，每次開程式都要重新抓字型。）
    from prism.paths import USER
    if hub is not None and hub.mock:
        profile = QWebEngineProfile(app)          # 測試用的假資料實例：無痕設定檔，不跟正式版搶快取資料夾
    else:
        profile = QWebEngineProfile("prism", app)
        profile.setPersistentStoragePath(str(USER / "web"))
        profile.setCachePath(str(USER / "web" / "cache"))
        profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.DiskHttpCache)
        profile.setHttpCacheMaximumSize(200 * 1024 * 1024)

    def set_frozen(page, frozen: bool) -> None:
        """看不到的頁面凍結：不跑程式、不重畫；要顯示前再恢復。"""
        try:
            want = QWebEnginePage.LifecycleState.Frozen if frozen else QWebEnginePage.LifecycleState.Active
            if page.lifecycleState() != want:
                page.setLifecycleState(want)
        except Exception:
            logging.debug("lifecycle change failed", exc_info=True)

    # ---------------- 主視窗
    class Main(QMainWindow):
        def closeEvent(self, e):
            e.ignore()
            self.hide()

        def hideEvent(self, e):
            super().hideEvent(e)
            QTimer.singleShot(300, lambda: set_frozen(view.page(), True) if not self.isVisible() or self.isMinimized() else None)

        def showEvent(self, e):
            set_frozen(view.page(), False)
            super().showEvent(e)

        def changeEvent(self, e):
            super().changeEvent(e)
            if self.isMinimized():
                QTimer.singleShot(300, lambda: set_frozen(view.page(), True) if self.isMinimized() else None)
            elif self.isVisible():
                set_frozen(view.page(), False)

    win = Main()
    win.setWindowTitle("稜鏡")
    view = QWebEngineView()
    view.setPage(QWebEnginePage(profile, view))
    view.page().setBackgroundColor(QColor("#0d0e10"))
    view.load(QUrl(base + "main.html"))
    win.setCentralWidget(view)
    win.resize(420, 760)
    win.setMinimumSize(380, 560)
    if not hidden:
        win.show()
    else:
        view.loadFinished.connect(lambda ok: set_frozen(view.page(), True) if not win.isVisible() else None)

    # ---------------- 遊戲浮層（透明、置頂、點擊穿透、不搶焦點）
    ov = QWidget(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint
                 | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
    ov.setAttribute(Qt.WA_TranslucentBackground)
    ov.setAttribute(Qt.WA_ShowWithoutActivating)
    ov.setAttribute(Qt.WA_TransparentForMouseEvents)
    ov_view = QWebEngineView(ov)
    ov_view.setPage(QWebEnginePage(profile, ov_view))
    ov_view.setAttribute(Qt.WA_TransparentForMouseEvents)
    ov_view.page().setBackgroundColor(Qt.transparent)
    ov_view.settings().setAttribute(QWebEngineSettings.ShowScrollBars, False)
    ov_view.load(QUrl(base + "overlay.html"))
    ov_view.loadFinished.connect(lambda ok: set_frozen(ov_view.page(), True) if not ov.isVisible() else None)
    last_geom = [None]

    def overlay_needed() -> bool:
        """浮層有東西要顯示才開；沒東西時把透明視窗整個收起來（並凍結），不要白白蓋在遊戲上。"""
        v = hub.view if hub is not None else None
        if v and (v.get("roster") or {}).get("stage") == "loading":
            return True                       # 載入畫面：每個人的卡片上顯示戰績（這時對局資料可能還沒好）
        if not v or not v.get("game"):
            return False
        st, a = v.get("settings") or {}, v.get("augments") or {}
        if any(a.get("offers") or []):
            return bool(st.get("overlayCards") or st.get("overlaySide"))
        return bool(st.get("overlayMini") and (v.get("game") or {}).get("mayhem"))

    dbg = {"loading": False, "last": None}

    def place_overlay():
        v = hub.view if hub is not None else None
        loading = (((v or {}).get("roster") or {}).get("stage") == "loading")
        rect = game_rect(need_front=not loading)
        if loading or dbg["loading"]:
            # 載入畫面浮層的判斷過程記到 log（狀態有變才寫一行），方便實戰除錯
            buf = ctypes.create_unicode_buffer(128)
            user32.GetWindowTextW(user32.GetForegroundWindow(), buf, 128)
            state = (loading, bool(rect), overlay_needed(), buf.value)
            if state != dbg["last"]:
                logging.getLogger("overlay").info("載入浮層：loading=%s rect=%s needed=%s 前景=%r", *state)
                dbg["last"] = state
            dbg["loading"] = loading
        if demo_overlay and not rect:
            rect = (0, 0, 1280, 800)       # 預覽：左上角一塊 16:10 區域
        if not rect or not overlay_needed():
            if ov.isVisible():
                ov.hide()
                set_frozen(ov_view.page(), True)
            return
        set_frozen(ov_view.page(), False)
        scr = QGuiApplication.screenAt(QRect(0, 0, 1, 1).center()) or QGuiApplication.primaryScreen()
        dpr = scr.devicePixelRatio()
        g = QRect(round(rect[0] / dpr), round(rect[1] / dpr), round(rect[2] / dpr), round(rect[3] / dpr))
        if g != last_geom[0]:
            ov.setGeometry(g)
            ov_view.setGeometry(0, 0, g.width(), g.height())
            last_geom[0] = g
        if not ov.isVisible():
            ov.show()

    # ---------------- 客戶端浮層：選角時在每位隊友那一列放近期戰績（跟遊戲浮層一樣透明、點擊穿透）
    cv = QWidget(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint
                 | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
    cv.setAttribute(Qt.WA_TranslucentBackground)
    cv.setAttribute(Qt.WA_ShowWithoutActivating)
    cv.setAttribute(Qt.WA_TransparentForMouseEvents)
    cv_view = QWebEngineView(cv)
    cv_view.setPage(QWebEnginePage(profile, cv_view))
    cv_view.setAttribute(Qt.WA_TransparentForMouseEvents)
    cv_view.page().setBackgroundColor(Qt.transparent)
    cv_view.settings().setAttribute(QWebEngineSettings.ShowScrollBars, False)
    cv_view.load(QUrl(base + "client.html"))
    cv_view.loadFinished.connect(lambda ok: set_frozen(cv_view.page(), True) if not cv.isVisible() else None)
    cv_geom = [None]

    def place_client_overlay():
        v = hub.view if hub is not None else None
        r = (v or {}).get("roster") or {}
        # 選角：一定顯示；房間：畫面上讀到名字（知道誰站哪面旗幟）才顯示
        need = r.get("stage") == "champselect" or (r.get("stage") == "lobby" and any(
            p.get("slot") is not None for t in r.get("teams") or [] for p in t))
        rect = client_rect() if need else None
        if not rect:
            if cv.isVisible():
                cv.hide()
                # 不馬上凍結：切回客戶端、接受對戰被拒絕等常常幾秒內又要顯示，凍結再恢復會慢半拍
                QTimer.singleShot(20000, lambda: set_frozen(cv_view.page(), True) if not cv.isVisible() else None)
            return
        set_frozen(cv_view.page(), False)
        scr = QGuiApplication.screenAt(QRect(rect[0], rect[1], 1, 1).center()) or QGuiApplication.primaryScreen()
        dpr = scr.devicePixelRatio()
        g = QRect(round(rect[0] / dpr), round(rect[1] / dpr), round(rect[2] / dpr), round(rect[3] / dpr))
        if g != cv_geom[0]:
            cv.setGeometry(g)
            cv_view.setGeometry(0, 0, g.width(), g.height())
            cv_geom[0] = g
        if not cv.isVisible():
            cv.show()

    timer = QTimer()
    timer.timeout.connect(place_client_overlay)
    timer.timeout.connect(place_overlay)
    timer.start(150)                      # 只比對狀態、很便宜；選完海克斯後浮層要馬上收

    # 視窗移動／切換前景時立刻重新定位（拖曳客戶端時浮層緊跟著，不用等下一輪計時器）
    WINEVENTPROC = ctypes.WINFUNCTYPE(None, wintypes.HANDLE, wintypes.DWORD, wintypes.HWND,
                                      wintypes.LONG, wintypes.LONG, wintypes.DWORD, wintypes.DWORD)

    def _on_win_event(_hook, event, hwnd, id_object, _child, _thread, _time):
        if id_object != 0:                # 只管視窗本身（OBJID_WINDOW），游標、捲軸等的事件不理
            return
        try:
            place_client_overlay()
            place_overlay()
        except Exception:
            logging.debug("win event placement failed", exc_info=True)

    win_event_cb = WINEVENTPROC(_on_win_event)
    user32.SetWinEventHook.restype = wintypes.HANDLE
    user32.SetWinEventHook.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.HMODULE, WINEVENTPROC,
                                       wintypes.DWORD, wintypes.DWORD, wintypes.DWORD]
    # EVENT_SYSTEM_FOREGROUND(3)、MOVESIZESTART/END(0x0A/0x0B)、MINIMIZESTART/END(0x16/0x17)；
    # EVENT_OBJECT_LOCATIONCHANGE(0x800B) 只掛在客戶端的程序上（全系統的太多）
    win_hooks = [user32.SetWinEventHook(3, 3, None, win_event_cb, 0, 0, 0),
                 user32.SetWinEventHook(0x0A, 0x0B, None, win_event_cb, 0, 0, 0),
                 user32.SetWinEventHook(0x16, 0x17, None, win_event_cb, 0, 0, 0)]
    loc_hook = [None, 0]

    def hook_client_moves():
        """客戶端重開後程序會變：每幾秒確認一次，掛在現在那個客戶端程序上。"""
        hwnd = user32.FindWindowW("RCLIENT", None)
        pid = wintypes.DWORD(0)
        if hwnd:
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value != loc_hook[1]:
            if loc_hook[0]:
                user32.UnhookWinEvent(wintypes.HANDLE(loc_hook[0]))
            loc_hook[0] = user32.SetWinEventHook(0x800B, 0x800B, None, win_event_cb, pid.value, 0, 0) if pid.value else None
            loc_hook[1] = pid.value

    hook_timer = QTimer()
    hook_timer.timeout.connect(hook_client_moves)
    hook_timer.start(3000)
    hook_client_moves()

    # ---------------- 系統匣
    tray = QSystemTrayIcon(icon)
    tray.setToolTip("稜鏡 — 海克斯大亂鬥助手")
    menu = QMenu()
    act_show = QAction("開啟主視窗")
    act_show.triggered.connect(lambda: (win.showNormal(), win.raise_(), win.activateWindow()))
    act_quit = QAction("結束")
    act_quit.triggered.connect(app.quit)
    menu.addAction(act_show)
    menu.addSeparator()
    menu.addAction(act_quit)
    tray.setContextMenu(menu)
    tray.activated.connect(lambda r: act_show.trigger() if r == QSystemTrayIcon.Trigger else None)
    tray.show()
    return app.exec()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", choices=["offers", "transmute", "ingame", "unknown", "champselect", "lobby", "loading", "four", "four169", "offline", "demo4"])
    ap.add_argument("--server-only", action="store_true")
    ap.add_argument("--hidden", action="store_true")
    ap.add_argument("--demo-overlay", action="store_true", help="沒開遊戲也把浮層蓋在主螢幕上（預覽用）")
    a = ap.parse_args()
    setup_logging(a.server_only)
    if not a.mock and not single_instance():
        logging.info("已經在執行")
        return
    hub, port = start_engine(a.mock)
    if a.server_only:
        print(f"http://127.0.0.1:{port}/", flush=True)
        while True:
            time.sleep(3600)
    sys.exit(run_gui(port, a.hidden, a.demo_overlay, hub))


if __name__ == "__main__":
    main()
