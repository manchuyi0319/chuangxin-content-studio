"""创芯内容台 · 桌面应用入口（pywebview + WebView2）。

启动：python main.py
打包：scripts/build.py → dist/创芯内容台/创芯内容台.exe
"""
from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

if getattr(sys, "frozen", False):
    ROOT = Path(sys.executable).resolve().parent          # 打包态：exe 同级（loose core/ 在这里）
else:
    ROOT = Path(__file__).resolve().parent               # 开发态：仓库根目录
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import APP_NAME, __version__, paths  # noqa: E402


def _single_instance():
    """用文件锁保证单实例；已有实例时提示并退出。"""
    if os.name != "nt":
        return True
    import ctypes
    import msvcrt

    lock_file = paths.workspace() / ".app.lock"
    f = open(lock_file, "a+", encoding="utf-8")
    try:
        f.write("x")
        f.flush()
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        return f
    except OSError:
        try:
            ctypes.windll.user32.MessageBoxW(0, f"{APP_NAME} 已经在运行。\n请查看系统托盘的图标。", APP_NAME, 0x40)
        except Exception:
            pass
        return None


def _ensure_version_file() -> None:
    vf = paths.app_root() / "version.json"
    if not vf.exists():
        import json

        vf.write_text(json.dumps({"version": __version__, "build": "2026-12-25"}, ensure_ascii=False, indent=2), encoding="utf-8")


def _notify(api, title: str, msg: str) -> None:
    try:
        if api._tray is not None:
            api._tray.notify(msg, title)
    except Exception:
        pass


def _build_tray(api, window):
    try:
        import pystray
        from PIL import Image
        from pystray import Menu, MenuItem
    except Exception:
        return None
    icon_path = paths.resource("app", "web", "assets", "icon.ico")
    try:
        img = Image.open(icon_path)
    except Exception:
        return None

    def on_open(icon, item):
        try:
            window.show()
        except Exception:
            pass

    def on_run(icon, item):
        res = api.run_pipeline(True)
        msg = "流水线已开始，完成后会提醒你" if res.get("ok") else (res.get("error") or "启动失败")
        _notify(api, APP_NAME, msg)

    def on_check(icon, item):
        res = api.check_update(False)
        _notify(api, APP_NAME, res.get("message") or "检查完成")

    def on_quit(icon, item):
        icon.stop()
        api.quit_app()

    menu = Menu(
        MenuItem("打开创芯内容台", on_open, default=True),
        MenuItem("立即跑一次流水线", on_run),
        MenuItem("检查更新", on_check),
        Menu.SEPARATOR,
        MenuItem("退出", on_quit),
    )
    icon = pystray.Icon("chuangxin_content_studio", img, APP_NAME, menu)
    return icon


def run() -> int:
    if "--version" in sys.argv or "-v" in sys.argv:
        print(f"{APP_NAME} v{__version__}")
        return 0
    if "--selftest" in sys.argv:
        import json

        from core.api import Api

        b = Api().bootstrap()
        print(json.dumps({"ok": True, "version": b["app"]["version"], "today_ready": b["summary"]["today_ready"],
                          "engines": {k: v["mode"] for k, v in b["engine_modes"].items()}}, ensure_ascii=False))
        return 0
    lock = _single_instance()
    if not lock:
        return 0
    _ensure_version_file()
    # 首次启动自动在桌面 / 开始菜单创建快捷方式（已存在则跳过；失败不影响使用）
    try:
        from core import shortcut

        shortcut.ensure_shortcuts()
    except Exception:
        pass

    # WebView2 在受限桌面/管理员令牌下默认沙箱会导致渲染进程起不来（窗口空白）。
    # 本应用只加载自带页面与 127.0.0.1 本地媒体，关闭 Chromium 沙箱换取可用性。
    os.environ.setdefault("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "--no-sandbox")

    import webview

    from core import api as api_mod
    from core import scheduler

    def _log(msg: str) -> None:
        paths.append_log("app.log", f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")

    _log(f"启动 {APP_NAME} v{__version__} (frozen={paths.is_frozen()})")
    api = api_mod.Api()
    _log("核心已初始化，打开窗口")
    index_html = paths.resource("app", "web", "index.html")
    window = webview.create_window(
        f"{APP_NAME} · v{__version__}",
        url=str(index_html),
        js_api=api,
        width=1460,
        height=940,
        min_size=(1180, 760),
        background_color="#F4F7FB",
    )
    api._window = window

    def on_closing():
        cfg = paths  # noqa: F841
        from core import config as cfgmod

        close_to_tray = bool(cfgmod.load_config().get("desktop", {}).get("close_to_tray", True))
        if close_to_tray and not scheduler.EXIT_REQUESTED["value"]:
            try:
                window.hide()
                _notify(api, APP_NAME, "已最小化到托盘，点托盘图标可重新打开")
            except Exception:
                pass
            return False
        return True

    window.events.closing += on_closing
    window.events.loaded += lambda: _log("界面已加载")

    def after_start():
        scheduler.start()
        tray = _build_tray(api, window)
        api._tray = tray
        if tray is not None:
            threading.Thread(target=tray.run, name="cx-tray", daemon=True).start()

        def watcher():
            while True:
                if scheduler.EXIT_REQUESTED["value"]:
                    try:
                        if api._tray is not None:
                            api._tray.stop()
                    except Exception:
                        pass
                    try:
                        window.destroy()
                    except Exception:
                        pass
                    time.sleep(0.8)
                    os._exit(0)
                time.sleep(0.4)

        threading.Thread(target=watcher, name="cx-exit-watch", daemon=True).start()

    try:
        webview.start(after_start, gui="edgechromium", private_mode=False, storage_path=str(paths.workspace() / "ui_data"))
    except Exception:
        # 回退：不带 gui 参数再试一次（由 pywebview 自动选择）
        webview.start(after_start, private_mode=False, storage_path=str(paths.workspace() / "ui_data"))
    finally:
        try:
            if api._tray is not None:
                api._tray.stop()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(run())
