"""桌面 / 开始菜单快捷方式：首次启动自动创建，设置页可一键重建；安装脚本也复用同一逻辑。"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from . import APP_NAME, paths

CSIDL_PROGRAMS = 0x0002
CSIDL_DESKTOPDIRECTORY = 0x0010
CREATE_NO_WINDOW = 0x08000000


def _known_folder(folder_id: int) -> Path | None:
    """读取 Windows 已知文件夹（桌面 / 开始菜单程序），支持被重定向（如 OneDrive 桌面）。"""
    if os.name != "nt":
        return None
    try:
        import ctypes

        buf = ctypes.create_unicode_buffer(260)
        rc = ctypes.windll.shell32.SHGetFolderPathW(None, folder_id, None, 0, buf)
        if rc == 0 and buf.value:
            return Path(buf.value)
    except Exception:
        pass
    return None


def desktop_dir() -> Path:
    p = _known_folder(CSIDL_DESKTOPDIRECTORY)
    if p and p.exists():
        return p
    fallback = Path.home() / "Desktop"
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


def programs_dir() -> Path | None:
    p = _known_folder(CSIDL_PROGRAMS)
    if p and p.exists():
        return p
    fallback = Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    if fallback.exists():
        return fallback
    return None


def _ps_quote(value: str | Path) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _icon_for(target: Path) -> str:
    ico = paths.resource("app", "web", "assets", "icon.ico")
    if ico.exists():
        return f"{ico},0"
    return f"{target},0"


def _create_lnk(lnk: Path, target: Path, desc: str = "") -> tuple[bool, str]:
    """用 PowerShell 的 WScript.Shell 创建 .lnk（不依赖第三方库）。"""
    if os.name != "nt":
        return False, "仅支持 Windows"
    try:
        lnk.parent.mkdir(parents=True, exist_ok=True)
    except Exception as e:  # noqa: BLE001
        return False, f"无法创建目录：{e}"
    script = (
        "$ErrorActionPreference = 'Stop'\n"
        "$sh = New-Object -ComObject WScript.Shell\n"
        f"$s = $sh.CreateShortcut({_ps_quote(lnk)})\n"
        f"$s.TargetPath = {_ps_quote(target)}\n"
        f"$s.WorkingDirectory = {_ps_quote(target.parent)}\n"
        f"$s.IconLocation = {_ps_quote(_icon_for(target))}\n"
        f"$s.Description = {_ps_quote(desc or APP_NAME)}\n"
        "$s.WindowStyle = 1\n"
        "$s.Save()\n"
    )
    fd, tmp_name = tempfile.mkstemp(prefix="cx_lnk_", suffix=".ps1")
    try:
        os.close(fd)
    except Exception:
        pass
    tmp = Path(tmp_name)
    try:
        tmp.write_text(script, encoding="utf-8-sig")
        p = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(tmp)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            timeout=40,
        )
        if p.returncode == 0 and lnk.exists():
            return True, ""
        enc = "mbcs" if os.name == "nt" else "utf-8"
        err = (p.stderr or b"").decode(enc, "replace").strip() or (p.stdout or b"").decode(enc, "replace").strip()
        return False, err[-300:] or f"退出码 {p.returncode}"
    except Exception as e:  # noqa: BLE001
        return False, f"{type(e).__name__}: {e}"
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except Exception:
            pass


def current_target() -> Path | None:
    """快捷方式指向的程序：打包态 = 当前 exe；开发态 = dist 里的打包版（若已构建）。"""
    if paths.is_frozen():
        return Path(sys.executable).resolve()
    exe = paths.app_root() / "dist" / "创芯内容台" / f"{APP_NAME}.exe"
    if exe.exists():
        return exe.resolve()
    return None


def create_shortcuts(force: bool = True, target: Path | None = None) -> dict:
    """在桌面与开始菜单创建快捷方式；返回 {ok, desktop, start_menu, errors}。"""
    target = Path(target).resolve() if target else current_target()
    if not target or not target.exists():
        return {"ok": False, "error": "找不到可执行程序（开发态请先运行 python scripts/build.py 打包）"}
    result: dict = {"ok": True, "target": str(target), "desktop": "", "start_menu": "", "errors": []}
    pairs: list[tuple[str, Path]] = [("desktop", desktop_dir() / f"{APP_NAME}.lnk")]
    prog = programs_dir()
    if prog is not None:
        pairs.append(("start_menu", prog / f"{APP_NAME}.lnk"))
    for key, lnk in pairs:
        if not force and lnk.exists():
            result[key] = str(lnk)
            continue
        ok, err = _create_lnk(lnk, target, desc=f"{APP_NAME} · 自媒体内容自动化流水线")
        if ok:
            result[key] = str(lnk)
        else:
            result["errors"].append(f"{key}: {err}")
    if result["errors"]:
        result["ok"] = bool(result["desktop"])
        result["error"] = "；".join(result["errors"])[:300]
    return result


def ensure_shortcuts() -> dict:
    """首次启动自动补快捷方式（仅打包态；已存在则不重复写）。"""
    if not paths.is_frozen():
        return {"ok": False, "skipped": "dev"}
    try:
        from . import config as cfgmod

        cfg = cfgmod.load_config()
        if not bool((cfg.get("desktop", {}) or {}).get("create_shortcut", True)):
            return {"ok": False, "skipped": "disabled"}
    except Exception:
        pass
    return create_shortcuts(force=False)
