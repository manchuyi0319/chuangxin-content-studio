# -*- coding: utf-8 -*-
"""打「给同事/老板的安装版」zip：干净程序目录 + 安装脚本 + 使用说明。

特点：
- 复用 release.collect 的排除规则：绝不带 workspace、本机麦田 config.json / 采集数据、日志、__pycache__；
- 顶层目录「创芯内容台/」，解压后双击「安装.bat」即可装到当前用户目录并创建桌面/开始菜单快捷方式；
- install.ps1 以 UTF-8 BOM 写入，避免 Windows PowerShell 5.1 中文乱码。

用法：python scripts/make_installer.py [--src dist/创芯内容台] [--out dist/releases] [--version 0.6.0]
"""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.release import collect  # noqa: E402

INSTALLER_DIR = ROOT / "scripts" / "installer"
TOP = "创芯内容台"
INSTALLER_FILES = ["安装.bat", "install.ps1", "使用说明.txt"]


def _bom(data: bytes) -> bytes:
    return data if data.startswith(b"\xef\xbb\xbf") else b"\xef\xbb\xbf" + data


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(ROOT / "dist" / "创芯内容台"))
    ap.add_argument("--out", default=str(ROOT / "dist" / "releases"))
    ap.add_argument("--version", default="")
    a = ap.parse_args()
    src = Path(a.src)
    if not src.is_dir():
        print(f"[installer] 找不到应用目录：{src}（先运行 scripts/build.py）")
        return 1
    version = a.version
    if not version:
        vf = src / "version.json"
        version = json.loads(vf.read_text(encoding="utf-8")).get("version", "0.0.0") if vf.exists() else "0.0.0"

    files: list[tuple[Path, str]] = []
    for p in collect(src):
        rel = p.relative_to(src).as_posix()
        # 双保险：安装版绝不夹带用户数据 / 日志 / 本机配置
        low = rel.lower()
        if (
            rel.startswith("workspace/")
            or "/workspace/" in rel
            or rel.startswith("logs/")
            or low.endswith(".log")
            or rel in ("engine/maitian/config.json", "engine/maitian/config.json.bak")
            or rel.startswith("engine/maitian/data/")
            or rel.startswith("engine/maitian/devices/")
            or rel == ".app.lock"
        ):
            continue
        files.append((p, rel))
    if not any(rel.endswith("创芯内容台.exe") for _, rel in files):
        print("[installer] 程序目录缺少 创芯内容台.exe，终止")
        return 1
    if not (src / "runtime" / "node" / "node.exe").exists():
        print("[installer] 警告：缺少 runtime/node/node.exe（安装版将无法只用内置采集，但仍可出片）")

    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    zpath = out_dir / f"创芯内容台-v{version}-win64-安装版.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p, rel in files:
            z.write(p, f"{TOP}/{rel}")
        for name in INSTALLER_FILES:
            fp = INSTALLER_DIR / name
            if not fp.exists():
                print(f"[installer] 缺少安装脚本文件：{fp}")
                return 1
            data = fp.read_bytes()
            if name.lower().endswith((".ps1", ".bat", ".txt")):
                data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            if name.lower().endswith(".ps1"):
                data = _bom(data)
            z.writestr(f"{TOP}/{name}", data)

    size_mb = zpath.stat().st_size / 1e6
    print(f"[installer] 输出：{zpath}")
    print(f"[installer] 版本：v{version} · 文件 {len(files) + len(INSTALLER_FILES)} 个（程序 {len(files)} + 安装脚本/说明 {len(INSTALLER_FILES)}）· 大小 {size_mb:.1f} MB")
    print("[installer] 顶层目录：创芯内容台/（解压后双击 安装.bat）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
