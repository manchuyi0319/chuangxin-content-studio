# -*- coding: utf-8 -*-
"""打包脚本：PyInstaller 打出 updater.exe 与 创芯内容台.exe（onedir）。

用法：
  python scripts/build.py            # 全量打包
  python scripts/build.py --no-clean # 增量（不清理 build）

产物：
  dist/创芯内容台/创芯内容台.exe        主程序
  dist/创芯内容台/updater.exe           独立更新器
  dist/创芯内容台/_internal/           PyInstaller 运行时（含 core、app/web 界面资源）
  dist/创芯内容台/engine/maitian/      麦田只读采集源码 + 内置发布助手
  dist/创芯内容台/runtime/node/        便携 Node 运行时（免安装）
  dist/创芯内容台/version.json
然后运行：python scripts/release.py  生成更新包 zip（已含 engine 与 runtime，同事解压即用）。
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"
APP_NAME = "创芯内容台"


def run(cmd: list[str]) -> None:
    print("\n>>>", " ".join(str(c) for c in cmd), flush=True)
    p = subprocess.run(cmd, cwd=str(ROOT))
    if p.returncode != 0:
        raise SystemExit(f"命令失败（{p.returncode}）")


def copy_docs(app_dir: Path) -> None:
    """随包带 docs 与 README，便于同事看引擎说明（core 已打进 _internal，不另放 loose 源码）。"""
    dst = app_dir / "core"
    if dst.exists():
        shutil.rmtree(dst)
    docs_dst = app_dir / "docs"
    if docs_dst.exists():
        shutil.rmtree(docs_dst)
    shutil.copytree(ROOT / "docs", docs_dst)
    for name in ("README.md",):
        if (ROOT / name).exists():
            shutil.copy2(ROOT / name, app_dir / name)


def copy_runtime(app_dir: Path, py: str) -> None:
    """复制便携 Node 运行时（缺失时自动下载），让麦田采集免装 Node。"""
    src = ROOT / "runtime" / "node"
    if not (src / "node.exe").exists():
        print("[build] 未找到 runtime/node/node.exe，自动下载…", flush=True)
        subprocess.run([py, str(ROOT / "scripts" / "fetch_runtime.py")], cwd=str(ROOT))
    dst = app_dir / "runtime" / "node"
    if dst.exists():
        shutil.rmtree(dst)
    if (src / "node.exe").exists():
        dst.mkdir(parents=True, exist_ok=True)
        for name in ("node.exe", "LICENSE"):
            if (src / name).exists():
                shutil.copy2(src / name, dst / name)
        print(f"[build] 已内置 Node 运行时：{dst / 'node.exe'}")
    else:
        print("[build] 警告：缺少 Node 运行时，麦田采集需系统已装 Node ≥ 22.5", flush=True)


def copy_maitian(app_dir: Path) -> None:
    """复制麦田只读采集源码 + 内置发布助手（不含本机 config.json 与 data/，首次启动自动生成）。"""
    src = ROOT / "engine" / "maitian"
    if not (src / "src" / "hub.mjs").exists():
        print("[build] 警告：缺少 engine/maitian 源码，跳过", flush=True)
        return
    dst = app_dir / "engine" / "maitian"
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)
    for name in ("src", "scripts", "plugin"):
        if (src / name).is_dir():
            shutil.copytree(src / name, dst / name)
    for name in ("package.json", "config.example.json", "LICENSE", "README.md"):
        if (src / name).exists():
            shutil.copy2(src / name, dst / name)
    print(f"[build] 已内置麦田只读采集 + 发布助手：{dst}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-clean", action="store_true")
    a = ap.parse_args()
    py = sys.executable

    BUILD.mkdir(exist_ok=True)
    DIST.mkdir(exist_ok=True)

    # 1) updater.exe（onefile，无第三方依赖）
    updater_out = BUILD / "updater_dist"
    run([
        py, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--noconsole",
        "--name", "updater",
        "--distpath", str(updater_out),
        "--workpath", str(BUILD / "work_updater"),
        "--specpath", str(BUILD),
        str(ROOT / "updater" / "updater_main.py"),
    ])

    # 2) 主程序（onedir，WebView2 壳 + 运行时；PyInstaller --noconfirm 会自行重建输出目录）
    cmd = [
        py, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed",
        "--name", APP_NAME,
        "--distpath", str(DIST),
        "--workpath", str(BUILD / "work_app"),
        "--specpath", str(BUILD),
        "--paths", str(ROOT),
        "--add-data", f"{ROOT / 'app' / 'web'};app/web",
        "--collect-all", "webview",
        "--collect-all", "pythonnet",
        "--collect-all", "clr_loader",
        "--hidden-import", "webview.platforms.edgechromium",
        "--hidden-import", "webview.platforms.winforms",
        "--hidden-import", "PIL._tkinter_finder",
        str(ROOT / "main.py"),
    ]
    run(cmd)

    app_dir = DIST / APP_NAME
    if not app_dir.exists():
        raise SystemExit("未找到打包产物目录：" + str(app_dir))

    # 3) 组装：docs + updater.exe + version.json + 内置运行时/麦田源码（开箱即用）
    copy_docs(app_dir)
    copy_runtime(app_dir, py)
    copy_maitian(app_dir)
    shutil.copy2(updater_out / "updater.exe", app_dir / "updater.exe")
    vf = ROOT / "version.json"
    if not vf.exists():
        vf.write_text(json.dumps({"version": "0.2.0", "build": "2026-12-25"}, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.copy2(vf, app_dir / "version.json")

    print("\n[done] 打包完成：" + str(app_dir / (APP_NAME + ".exe")))
    print("下一步：python scripts/release.py  → 生成更新包 zip 到 dist/releases/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
