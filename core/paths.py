"""路径解析：开发态（源码运行）与打包态（PyInstaller onedir）通用。"""
from __future__ import annotations

import sys
from pathlib import Path


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def app_root() -> Path:
    """应用根目录：打包态为 exe 所在目录，开发态为仓库根目录（含 main.py）。"""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def resource(*parts: str) -> Path:
    """只读资源路径（打包后在 _internal 内，开发态在仓库内）。"""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        p = Path(meipass).joinpath(*parts)
        if p.exists():
            return p
    return app_root().joinpath(*parts)


def workspace() -> Path:
    """用户数据目录（便携：拷走即迁移）。"""
    w = app_root() / "workspace"
    for sub in (
        "",
        "assets",
        "outbox",
        "data",
        "logs",
        "backups",
        "imports",
        "exports",
        "downloads",
        "updates",
        "updates/inbox",
        "updates/staged",
        "updates/rollback",
    ):
        (w / sub).mkdir(parents=True, exist_ok=True)
    return w


def db_path() -> Path:
    return workspace() / "data" / "ops.sqlite"


def config_path() -> Path:
    return workspace() / "config.json"


def log_path() -> Path:
    return workspace() / "logs" / "app.log"


def append_log(name: str, text: str, max_bytes: int = 1_500_000, keep: int = 3) -> None:
    """按大小轮转写日志：超过 max_bytes 时把 xxx.log → xxx.log.1 …，最多保留 keep 份。"""
    import os

    p = workspace() / "logs" / name
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.exists() and p.stat().st_size > max_bytes:
            for i in range(keep - 1, 0, -1):
                src = p.with_name(p.name + f".{i}")
                if src.exists():
                    os.replace(src, p.with_name(p.name + f".{i + 1}"))
            os.replace(p, p.with_name(p.name + ".1"))
        with open(p, "a", encoding="utf-8") as f:
            f.write(text)
    except Exception:
        pass
