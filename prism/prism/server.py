"""本機 HTTP 伺服器：提供介面檔案、目前狀態（SSE 即時推送）、英雄攻略、設定。
只綁 127.0.0.1。"""
from __future__ import annotations

import json
import logging
import mimetypes
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import recommend as R
from .data import DATASET
from .paths import UI
from .settings import SETTINGS_STORE

log = logging.getLogger("server")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("application/javascript", ".js")


def make_handler(hub):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _json(self, obj, code=200):
            body = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            u = urlparse(self.path)
            p = u.path
            if p == "/api/state":
                return self._json(hub.view)
            if p == "/api/events":
                return self._sse((parse_qs(u.query).get("scope") or [""])[0])
            if p == "/api/champions":
                return self._json(sorted(({"id": c["id"], "name": c["name"], "title": c.get("title", ""),
                                           "icon": c.get("iconUrl"), "alias": c["alias"]}
                                          for c in DATASET.champions.values()), key=lambda c: c["name"]))
            if p == "/api/augments":
                return self._json(sorted(({"id": a["id"], "name": a["name"], "icon": a.get("iconUrl"),
                                           "rarity": a.get("rarityName", "")} for a in DATASET.augments.values()),
                                         key=lambda a: ({"prismatic": 0, "gold": 1, "silver": 2}.get(a["rarity"], 3), a["name"])))
            if p == "/api/codex":
                return self._json(R.codex_list())
            if p.startswith("/api/codex/"):
                try:
                    g = R.codex_detail(int(p.rsplit("/", 1)[1]))
                except ValueError:
                    g = None
                return self._json(g or {"error": "not found"}, 200 if g else 404)
            if p == "/api/profile":
                return self._json(hub.profile())
            if p.startswith("/api/player/"):
                return self._json(hub.player_games(p.rsplit("/", 1)[1]))
            if p.startswith("/api/guide/"):
                try:
                    g = R.guide(int(p.rsplit("/", 1)[1]))
                except ValueError:
                    g = None
                return self._json(g or {"error": "not found"}, 200 if g else 404)
            return self._static(p)

        def do_POST(self):
            if urlparse(self.path).path == "/api/discord-test":
                if hub.discord is None:
                    return self._json({"error": "測試模式沒有連 Discord"}, 400)
                hub.discord.test(hub.demo_view(), 60)
                hub.poke()
                return self._json({"ok": True, "seconds": 60})
            if urlparse(self.path).path == "/api/augments/fix":
                n = int(self.headers.get("Content-Length", 0))
                try:
                    body = json.loads(self.rfile.read(n) or b"{}")
                    ok = hub.fix_pick(int(body["index"]), int(body["id"]))
                except (ValueError, KeyError, TypeError):
                    return self._json({"error": "bad request"}, 400)
                return self._json({"ok": ok}, 200 if ok else 409)
            if urlparse(self.path).path != "/api/settings":
                return self._json({"error": "not found"}, 404)
            n = int(self.headers.get("Content-Length", 0))
            try:
                patch = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                return self._json({"error": "bad json"}, 400)
            data = SETTINGS_STORE.update(patch)
            hub.poke()
            return self._json(data)

        def _static(self, p):
            if p in ("", "/"):
                p = "/main.html"
            f = (UI / p.lstrip("/")).resolve()
            if UI not in f.parents or not f.is_file():
                return self._json({"error": "not found"}, 404)
            body = f.read_bytes()
            if f.name in ("main.html", "overlay.html", "client.html"):
                body = _inject_theme(body, self.path)
            self.send_response(200)
            self.send_header("Content-Type", (mimetypes.guess_type(f.name)[0] or "application/octet-stream") + "; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _sse(self, scope: str = ""):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            v, last = -1, b""
            try:
                while True:
                    nv = hub.wait(v, timeout=15)
                    if nv != v:
                        v = nv
                        data = json.dumps(_scoped(hub.view, scope), ensure_ascii=False).encode()
                        if data == last:      # 這個頁面用得到的部分沒變（例如只有遊戲時間在跑）：不送
                            continue
                        last = data
                        self.wfile.write(b"data: " + data + b"\n\n")
                    else:
                        self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass

    return H


def _scoped(view: dict, scope: str) -> dict:
    """浮層只拿它用得到的欄位：遊戲時間、KDA、Discord 等每 0.5 秒在變的東西不送，畫面沒變就完全不推。"""
    if scope == "client" and view:
        r = view.get("roster")
        return {"settings": view.get("settings"), "roster": r if (r or {}).get("stage") in ("champselect", "lobby") else None}
    if scope != "overlay" or not view:
        return view
    g = view.get("game")
    return {
        "settings": view.get("settings"), "data": view.get("data"),
        "game": {"champion": g.get("champion"), "mayhem": g.get("mayhem")} if g else None,
        "augments": view.get("augments"),
        # 載入畫面才送其他玩家的戰績；選角／房間時浮層不顯示
        "roster": view.get("roster") if (view.get("roster") or {}).get("stage") == "loading" else None,
    }


_ASSETS: dict = {}


def theme_assets() -> dict:
    """ui/theme_assets.json（tools/build_skins.py 產生）：每個風格的樣式檔與字型網址。"""
    f = UI / "theme_assets.json"
    mt = f.stat().st_mtime if f.exists() else 0
    if _ASSETS.get("_mt") != mt:
        _ASSETS.clear()
        _ASSETS.update(json.loads(f.read_text(encoding="utf-8")) if f.exists() else {})
        _ASSETS["_mt"] = mt
    return _ASSETS


def _inject_theme(body: bytes, path: str) -> bytes:
    """頁面一開始就只載入「目前風格」的樣式與字型（不再整包載入），也避免切換瞬間沒套到樣式。"""
    from urllib.parse import parse_qs
    q = parse_qs(urlparse(path).query)
    tid = (q.get("theme") or [SETTINGS_STORE.get("theme")])[0]
    a = theme_assets().get(tid) or {}
    links = ""
    if a.get("fonts"):
        links += f'<link rel="stylesheet" href="{a["fonts"]}" data-theme-asset="fonts:{tid}">\n'
    if a.get("css"):
        links += f'<link rel="stylesheet" href="{a["css"]}" data-theme-asset="css:{tid}">\n'
    html = body.decode("utf-8").replace("<!--THEME-ASSETS-->", links).replace("__THEME__", tid)
    if not SETTINGS_STORE.get("motion"):
        html = html.replace('<body class="', '<body class="no-motion ', 1)
    return html.encode("utf-8")


class _Server(ThreadingHTTPServer):
    # Windows 上 SO_REUSEADDR 會讓兩個程式綁同一個埠，改用獨佔
    allow_reuse_address = False

    def server_bind(self):
        import socket
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def serve(hub, port: int = 47815) -> int:
    for p in range(port, port + 20):
        try:
            srv = _Server(("127.0.0.1", p), make_handler(hub))
            break
        except OSError:
            continue
    else:
        raise RuntimeError("找不到可用的連接埠")
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True, name="http").start()
    log.info("介面伺服器：http://127.0.0.1:%d/", srv.server_port)
    return srv.server_port
