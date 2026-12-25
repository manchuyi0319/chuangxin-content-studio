# -*- coding: utf-8 -*-
"""打更新包：把打包后的应用目录压成 `创芯内容台-vX.Y.Z-win64.zip`，并写 update.json / files.sha256。

用法：
  python scripts/release.py [--src dist/创芯内容台] [--out dist/releases] [--version 0.2.0]
                            [--notes "更新说明"] [--min-version 0.1.0] [--paused]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXCLUDE_DIRS = {"workspace", "dist", "build", "downloads", "backups", "__pycache__", ".git"}
EXCLUDE_FILES = {".app.lock"}
# 包内包含 engine/（麦田源码+发布助手）与 runtime/（便携 Node）→ 同事解压即用；
# 但本机配置 / 采集数据 / 浏览器配置永不进包（各自机器首次启动自动生成）。
EXCLUDE_REL_PREFIX = (
    "engine/maitian/config.json",
    "engine/maitian/config.json.bak",
    "engine/maitian/data/",
    "engine/maitian/devices/",
    "engine/maitian/docs/",
    "engine/maitian/examples/",
    "engine/maitian/tests/",
    "engine/maitian/skills/",
)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def collect(src: Path) -> list[Path]:
    out = []
    for p in sorted(src.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(src)
        if any(part in EXCLUDE_DIRS for part in rel.parts[:-1]):
            continue
        rel_posix = rel.as_posix()
        if any(rel_posix == pref or rel_posix.startswith(pref) for pref in EXCLUDE_REL_PREFIX):
            continue
        if rel.name in EXCLUDE_FILES or rel.suffix in (".pyc", ".pyo"):
            continue
        out.append(p)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(ROOT / "dist" / "创芯内容台"))
    ap.add_argument("--out", default=str(ROOT / "dist" / "releases"))
    ap.add_argument("--version", default="")
    ap.add_argument("--notes", default="")
    ap.add_argument("--min-version", default="0.1.0")
    ap.add_argument("--paused", action="store_true")
    a = ap.parse_args()

    src = Path(a.src)
    if not src.is_dir():
        print(f"[release] 找不到应用目录：{src}（先运行 scripts/build.py）")
        return 1
    vf = src / "version.json"
    version = a.version
    build = datetime.now().strftime("%Y-%m-%d")
    if not version:
        if vf.exists():
            meta = json.loads(vf.read_text(encoding="utf-8"))
            version, build = meta.get("version", "0.0.0"), meta.get("build", build)
        else:
            version = "0.0.0"
    if not vf.exists():
        vf.write_text(json.dumps({"version": version, "build": build}, ensure_ascii=False, indent=2), encoding="utf-8")

    files = collect(src)
    manifest = {p.relative_to(src).as_posix(): sha256(p) for p in files}
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    zip_name = f"创芯内容台-v{version}-win64.zip"
    zip_path = out_dir / zip_name

    update_meta = {
        "version": version,
        "build": build,
        "published_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S+08:00"),
        "min_version": a.min_version,
        "paused": bool(a.paused),
        "notes": a.notes or f"创芯内容台 v{version}",
    }
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr("update.json", json.dumps(update_meta, ensure_ascii=False, indent=2))
        z.writestr("files.sha256", "\n".join(f"{h}  {rel}" for rel, h in sorted(manifest.items())) + "\n")
        for p in files:
            rel = p.relative_to(src).as_posix()
            if rel in ("update.json", "files.sha256"):
                continue
            z.write(p, rel)
    sys.path.insert(0, str(ROOT))
    from core.updater import inspect_zip  # 复用校验，确保发布包自检通过

    chk = inspect_zip(zip_path)
    print(f"[release] 输出：{zip_path}")
    print(f"[release] 版本：v{version} · 文件 {len(files)} 个 · 大小 {zip_path.stat().st_size / 1e6:.1f} MB")
    print(f"[release] 自检：{chk}")
    return 0 if chk.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
