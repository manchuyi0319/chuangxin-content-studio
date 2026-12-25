# -*- coding: utf-8 -*-
"""下载内置 Node 运行时（便携 node.exe），让「麦田只读采集」不再要求同事自己装 Node.js。

用法：
  python scripts/fetch_runtime.py            # 已存在则跳过
  python scripts/fetch_runtime.py --force    # 强制重下
产物：
  runtime/node/node.exe      便携运行时（约 80MB，随发布包分发，不进 git）
  runtime/node/LICENSE

可用环境变量 CX_NODE_MIRROR 指向镜像（默认 https://nodejs.org/dist）。
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NODE_VERSION = "v22.14.0"
DIST = ROOT / "runtime" / "node"
EXE = DIST / "node.exe"


def _mirror() -> str:
    return (os.environ.get("CX_NODE_MIRROR") or "https://nodejs.org/dist").rstrip("/")


def _download(url: str, dest: Path, timeout: int = 300) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "chuangxin-content-studio/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r, tmp.open("wb") as f:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
    os.replace(tmp, dest)


def fetch(force: bool = False) -> int:
    if EXE.exists() and EXE.stat().st_size > 20_000_000 and not force:
        print(f"[runtime] 已存在：{EXE}（{EXE.stat().st_size / 1e6:.0f} MB）")
        return 0
    base = f"{_mirror()}/{NODE_VERSION}"
    DIST.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    # 1) 优先直接取单文件 node.exe（最小）
    try:
        print(f"[runtime] 下载 {base}/win-x64/node.exe …", flush=True)
        _download(f"{base}/win-x64/node.exe", EXE)
    except Exception as e:  # noqa: BLE001
        errors.append(f"node.exe：{e}")
        # 2) 回退：下载官方 zip 只解出 node.exe
        try:
            zp = DIST / f"node-{NODE_VERSION}-win-x64.zip"
            print(f"[runtime] 回退下载 {base}/node-{NODE_VERSION}-win-x64.zip …", flush=True)
            _download(f"{base}/node-{NODE_VERSION}-win-x64.zip", zp)
            with zipfile.ZipFile(zp) as z:
                name = next(n for n in z.namelist() if n.endswith("/node.exe"))
                with z.open(name) as src, EXE.open("wb") as dst:
                    dst.write(src.read())
            try:
                zp.unlink()
            except Exception:
                pass
        except Exception as e2:  # noqa: BLE001
            errors.append(f"zip：{e2}")
    if not EXE.exists() or EXE.stat().st_size < 20_000_000:
        print("[runtime] 下载失败：" + "；".join(errors), file=sys.stderr)
        print("[runtime] 可手动把 node.exe 放到 runtime/node/node.exe，或设置 CX_NODE_MIRROR 镜像后重试", file=sys.stderr)
        return 1
    try:
        _download(f"{base}/LICENSE", DIST / "LICENSE", timeout=60)
        if (DIST / "LICENSE").stat().st_size < 1000:
            raise RuntimeError("license too small")
    except Exception:
        try:  # 官方 dist 目录没有 LICENSE 时回退到 GitHub 源码库
            _download(f"https://raw.githubusercontent.com/nodejs/node/{NODE_VERSION}/LICENSE", DIST / "LICENSE", timeout=60)
        except Exception:
            pass
    ver = ""
    try:
        p = subprocess.run([str(EXE), "-v"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20)
        ver = p.stdout.decode("utf-8", "replace").strip()
    except Exception:  # noqa: BLE001
        pass
    print(f"[runtime] 完成：{EXE} · {ver or '版本未知'} · {EXE.stat().st_size / 1e6:.0f} MB")
    return 0 if ver.startswith("v") else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    return fetch(force=a.force)


if __name__ == "__main__":
    raise SystemExit(main())
