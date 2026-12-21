"""打包成可以直接執行的 Windows 程式（PyInstaller，資料夾版）。

用法（在 prism/ 底下）：
    .venv/Scripts/python.exe tools/build_exe.py            # 產生 dist/Prism/Prism.exe 和 dist/Prism-<版本>-win64.zip
    .venv/Scripts/python.exe tools/build_exe.py --no-zip

為什麼是「資料夾版」而不是單一 exe：
- 單一 exe 每次開都要先把 300 MB 解壓到暫存資料夾，開程式要多等十幾秒；
- 單一 exe 的自解壓行為比較容易被防毒軟體誤判。
使用者資料（設定、快取、戰績）放在 %LOCALAPPDATA%\\Prism，更新時直接覆蓋程式資料夾即可。
"""
from __future__ import annotations

import argparse
import os
import datetime as dt
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
DIST = Path(os.environ.get("PRISM_DIST") or ROOT / "dist")   # 舊的輸出資料夾被鎖住時可以換地方


def make_icon(path: Path) -> None:
    """程式圖示：跟系統匣一樣的稜鏡六角形。"""
    from PIL import Image, ImageDraw
    sizes = [16, 24, 32, 48, 64, 128, 256]
    big = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    hexa = [(128, 8), (240, 68), (240, 188), (128, 248), (16, 188), (16, 68)]
    d.polygon(hexa, fill="#d7a8ff")
    d.polygon([(128, 8), (240, 68), (128, 128)], fill="#ffd89b")
    d.polygon([(240, 68), (240, 188), (128, 128)], fill="#9fe8ff")
    d.polygon([(16, 188), (16, 68), (128, 128)], fill="#ffb3c7")
    path.parent.mkdir(parents=True, exist_ok=True)
    big.save(path, sizes=[(s, s) for s in sizes])


def prune(out: Path) -> int:
    """刪掉用不到的大檔（約可省 200 MB）：Qt 的 QML／3D／開發者工具、其他語言的翻譯、OpenCV 的影片解碼器。
    Qt 的 DLL 用「實際被載入的相依關係」判斷：從所有 .pyd／外掛往下追 PE 匯入表，沒被用到的 Qt6*.dll 才刪。"""
    import pefile
    internal = out / "_internal"
    pyside = internal / "PySide6"
    removed = 0

    def rm(p: Path):
        nonlocal removed
        if p.is_dir():
            removed += sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
            shutil.rmtree(p)
        elif p.exists():
            removed += p.stat().st_size
            p.unlink()

    rm(pyside / "qml")
    for f in (pyside / "resources").glob("qtwebengine_devtools_resources*.pak"):
        rm(f)
    for f in (pyside / "resources").glob("*.debug.pak"):
        rm(f)
    tr = pyside / "translations"
    for f in tr.glob("*.qm"):
        rm(f)
    for f in (tr / "qtwebengine_locales").glob("*.pak"):
        if f.stem not in ("en-US", "zh-TW", "zh-CN"):
            rm(f)
    for f in (internal / "cv2").glob("opencv_videoio_ffmpeg*.dll"):
        rm(f)
    # Qt 外掛：只留視窗、圖片格式、TLS（下載資料用 https）
    plug = pyside / "plugins"
    if plug.exists():
        for d in plug.iterdir():
            if d.is_dir() and d.name not in ("platforms", "imageformats", "styles", "tls", "iconengines", "platforminputcontexts"):
                rm(d)
    # 相依關係
    dlls = {f.name.lower(): f for f in internal.rglob("*.dll")}
    seen: set[str] = set()
    todo = [f for f in internal.rglob("*.pyd")] + [f for f in plug.rglob("*.dll")] + [internal.parent / "Prism.exe"]
    todo += [pyside / "Qt6WebEngineCore.dll", pyside / "QtWebEngineProcess.exe"]
    while todo:
        f = todo.pop()
        if not f.exists() or f.name.lower() in seen:
            continue
        seen.add(f.name.lower())
        try:
            pe = pefile.PE(str(f), fast_load=True)
            pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
                                                   pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"]])
            entries = list(getattr(pe, "DIRECTORY_ENTRY_IMPORT", [])) + list(getattr(pe, "DIRECTORY_ENTRY_DELAY_IMPORT", []))
            for e in entries:
                n = e.dll.decode(errors="ignore").lower()
                if n in dlls:
                    todo.append(dlls[n])
            pe.close()
        except Exception as e:
            print("  （讀不到相依：", f.name, e, "）")
    for name, f in dlls.items():
        if name.startswith("qt6") and name not in seen and f.parent == pyside:
            rm(f)
    return removed


def version() -> str:
    try:
        v = subprocess.run(["git", "describe", "--tags", "--always", "--dirty"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    except OSError:
        v = ""
    return v or dt.date.today().strftime("%Y%m%d")


def main() -> int:
    for st in (sys.stdout, sys.stderr):      # GitHub 的 Windows 主機預設 cp1252，印中文會當掉
        try:
            st.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-zip", action="store_true")
    a = ap.parse_args()
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("缺少 PyInstaller：uv pip install --python .venv pyinstaller")
        return 1
    ico = BUILD / "prism.ico"
    make_icon(ico)
    ver = version()
    (BUILD / "version.txt").write_text(ver, encoding="utf-8")
    args = [
        sys.executable, "-m", "PyInstaller", "app.py",
        "--noconfirm", "--clean", "--windowed", "--name", "Prism", "--icon", str(ico),
        "--distpath", str(DIST), "--workpath", str(BUILD / "pyi"), "--specpath", str(BUILD),
        "--add-data", f"{ROOT / 'ui'};ui",
        "--add-data", f"{BUILD / 'version.txt'};.",
        "--collect-data", "rapidocr", "--collect-submodules", "rapidocr",
        "--collect-data", "pypresence",
        # 用不到的大模組
        "--exclude-module", "tkinter", "--exclude-module", "matplotlib", "--exclude-module", "IPython",
        "--exclude-module", "PySide6.Qt3DCore", "--exclude-module", "PySide6.QtMultimedia",
        "--exclude-module", "PySide6.QtQuick3D", "--exclude-module", "PySide6.QtCharts",
        "--exclude-module", "PySide6.QtDataVisualization", "--exclude-module", "PySide6.QtPdf",
    ]
    print(" ".join(args[3:]))
    r = subprocess.run(args, cwd=ROOT)
    if r.returncode:
        return r.returncode
    out = DIST / "Prism"
    # 使用者資料不打包（每個人自己的設定、快取）
    for junk in ("userdata",):
        shutil.rmtree(out / "_internal" / junk, ignore_errors=True)
    print(f"刪掉用不到的檔案：{prune(out) / 1e6:.0f} MB")
    size = sum(f.stat().st_size for f in out.rglob("*") if f.is_file())
    print(f"完成：{out / 'Prism.exe'}（資料夾 {size / 1e6:.0f} MB）")
    if not a.no_zip:
        z = DIST / f"Prism-{ver}-win64.zip"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for f in out.rglob("*"):
                if f.is_file():
                    zf.write(f, Path("Prism") / f.relative_to(out))
        print(f"壓縮檔：{z}（{z.stat().st_size / 1e6:.0f} MB）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
