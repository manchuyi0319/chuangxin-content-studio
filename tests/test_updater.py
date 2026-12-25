# -*- coding: utf-8 -*-
"""自动更新闭环测试（不依赖打包版）：正常包覆盖 / 保留数据 / 坏包拒绝 / 降级拒绝 / 回滚。

运行：python tests/test_updater.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def make_pkg(dirpath: Path, version: str, marker: str) -> None:
    (dirpath / "app").mkdir(parents=True, exist_ok=True)
    (dirpath / "core").mkdir(parents=True, exist_ok=True)
    (dirpath / "app" / "index.html").write_text(f"<h1>{marker}</h1>", encoding="utf-8")
    (dirpath / "core" / "mod.py").write_text(f"VERSION = '{version}'\nMARK = '{marker}'\n", encoding="utf-8")
    # v0.5：麦田源码与 Node 运行时随更新包下发（开箱即用）
    (dirpath / "engine" / "maitian" / "src").mkdir(parents=True, exist_ok=True)
    (dirpath / "engine" / "maitian" / "plugin" / "lib").mkdir(parents=True, exist_ok=True)
    (dirpath / "engine" / "maitian" / "src" / "hub.mjs").write_text(f"// HUB {marker}\n", encoding="utf-8")
    (dirpath / "engine" / "maitian" / "plugin" / "lib" / "publish.js").write_text(f"// PLUGIN {marker}\n", encoding="utf-8")
    (dirpath / "runtime" / "node").mkdir(parents=True, exist_ok=True)
    (dirpath / "runtime" / "node" / "node.exe").write_bytes(b"MZ-fake-node-" + version.encode())
    (dirpath / "version.json").write_text(json.dumps({"version": version, "build": "2026-12-25"}), encoding="utf-8")
    (dirpath / "创芯内容台.exe").write_bytes(b"MZ-fake-exe-" + version.encode())


def release(src: Path, out: Path, version: str) -> Path:
    p = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "release.py"), "--src", str(src), "--out", str(out), "--version", version, "--notes", f"test {version}"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    log = p.stdout.decode("utf-8", "replace")
    assert p.returncode == 0, log
    return out / f"创芯内容台-v{version}-win64.zip"


def run_updater(zip_path: Path, target: Path, rollback: Path, dry: bool = False) -> subprocess.CompletedProcess:
    cmd = [
        sys.executable, str(ROOT / "updater" / "updater_main.py"),
        "--apply", str(zip_path), "--target", str(target), "--rollback-dir", str(rollback),
        "--exe-name", "创芯内容台.exe", "--no-restart",
    ]
    if dry:
        cmd.append("--dry-run")
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="cx_update_test_"))
    try:
        target = tmp / "target"
        (target / "workspace" / "data").mkdir(parents=True)
        (target / "engine" / "maitian" / "src").mkdir(parents=True)
        (target / "engine" / "maitian" / "data").mkdir(parents=True)
        (target / "workspace" / "data" / "keep.txt").write_text("用户数据不能动", encoding="utf-8")
        (target / "engine" / "maitian" / "src" / "hub.mjs").write_text("// HUB OLD\n", encoding="utf-8")
        (target / "engine" / "maitian" / "config.json").write_text('{"local": 1}', encoding="utf-8")
        (target / "engine" / "maitian" / "data" / "hub.db").write_text("本机采集数据", encoding="utf-8")
        old = tmp / "old"
        make_pkg(old, "0.1.0", "OLD")
        shutil.copytree(old / "app", target / "app")
        shutil.copytree(old / "core", target / "core")
        shutil.copy2(old / "version.json", target / "version.json")
        shutil.copy2(old / "创芯内容台.exe", target / "创芯内容台.exe")
        shutil.copy2(ROOT / "updater" / "updater_main.py", target / "updater.exe")  # 占位（测试用 py 执行）

        new = tmp / "new"
        make_pkg(new, "0.2.0", "NEW")
        z_ok = release(new, tmp / "rel", "0.2.0")
        rollback = target / "workspace" / "updates" / "rollback"

        # 1) dry-run 不改任何文件
        p = run_updater(z_ok, target, rollback, dry=True)
        assert p.returncode == 0, p.stdout.decode("utf-8", "replace")
        assert json.loads((target / "version.json").read_text(encoding="utf-8"))["version"] == "0.1.0"

        # 2) 正常更新：文件替换、engine/runtime 随包更新、engine 本机配置与数据保留、workspace 不动
        p = run_updater(z_ok, target, rollback)
        assert p.returncode == 0, p.stdout.decode("utf-8", "replace")
        assert json.loads((target / "version.json").read_text(encoding="utf-8"))["version"] == "0.2.0"
        assert "NEW" in (target / "app" / "index.html").read_text(encoding="utf-8")
        assert "NEW" in (target / "core" / "mod.py").read_text(encoding="utf-8")
        assert (target / "workspace" / "data" / "keep.txt").read_text(encoding="utf-8") == "用户数据不能动"
        assert "NEW" in (target / "engine" / "maitian" / "src" / "hub.mjs").read_text(encoding="utf-8")
        assert (target / "engine" / "maitian" / "plugin" / "lib" / "publish.js").exists()
        assert (target / "runtime" / "node" / "node.exe").exists()
        assert (target / "engine" / "maitian" / "config.json").read_text(encoding="utf-8") == '{"local": 1}', "本机 config.json 应保留"
        assert (target / "engine" / "maitian" / "data" / "hub.db").read_text(encoding="utf-8") == "本机采集数据", "本机采集数据应保留"
        rb = list(rollback.glob("0.1.0_*"))
        assert rb and (rb[0] / "app" / "index.html").exists(), "旧版未备份到 rollback"
        st = json.loads((target / "workspace" / "updates" / "state.json").read_text(encoding="utf-8"))
        assert st["applied"] == "0.2.0"
        man = json.loads((rb[0] / "manifest.json").read_text(encoding="utf-8"))
        assert "engine/maitian/config.json" in (man.get("preserved") or []), man
        print("PASS 1 正常包：覆盖 + engine/runtime 随包更新 + 保留本机配置/数据 + workspace 不动 + 备份旧版")

        # 3) 坏包（篡改内容）：拒绝且文件不变
        bad = tmp / "bad.zip"
        with zipfile.ZipFile(z_ok) as zin, zipfile.ZipFile(bad, "w") as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "app/index.html":
                    data += b"<script>evil()</script>"
                zout.writestr(item, data)
        p = run_updater(bad, target, rollback)
        assert p.returncode != 0, "坏包应当被拒绝"
        out = p.stdout.decode("utf-8", "replace")
        assert "校验失败" in out, out
        assert json.loads((target / "version.json").read_text(encoding="utf-8"))["version"] == "0.2.0"
        print("PASS 2 坏包：sha256 不匹配被拒绝，文件未动")

        # 4) 降级包（版本更低）：拒绝
        low = tmp / "low"
        make_pkg(low, "0.1.5", "LOW")
        z_low = release(low, tmp / "rel", "0.1.5")
        p = run_updater(z_low, target, rollback)
        assert p.returncode != 0, "低版本包应当被拒绝"
        assert "版本未升高" in p.stdout.decode("utf-8", "replace")
        print("PASS 3 低版本包：拒绝")

        # 5) 包内缺少清单文件：拒绝
        half = tmp / "half.zip"
        with zipfile.ZipFile(z_ok) as zin, zipfile.ZipFile(half, "w") as zout:
            for item in zin.infolist():
                if item.filename == "files.sha256":
                    continue
                zout.writestr(item, zin.read(item.filename))
        p = run_updater(half, target, rollback)
        assert p.returncode != 0 and "缺少 files.sha256" in p.stdout.decode("utf-8", "replace")
        print("PASS 4 缺清单包：拒绝")

        # 6) 回滚：模拟覆盖到一半失败（目标 core 被只读文件占用 → 触发异常后还原）
        pkg = tmp / "pkg_rollback"
        make_pkg(pkg, "0.3.0", "ROLLBACK_TEST")
        z_rb = release(pkg, tmp / "rel", "0.3.0")
        # 把 target/version.json 改成只读，copytree 前 os.replace 会失败 → 回滚
        vf = target / "version.json"
        import os
        os.chmod(vf, 0o444)
        p = run_updater(z_rb, target, rollback)
        os.chmod(vf, 0o644)
        out = p.stdout.decode("utf-8", "replace")
        assert p.returncode != 0, out
        assert "回滚" in out, out
        assert json.loads((target / "version.json").read_text(encoding="utf-8"))["version"] == "0.2.0", "回滚后应回到 0.2.0"
        assert "NEW" in (target / "app" / "index.html").read_text(encoding="utf-8"), "回滚后旧版文件应还原"
        assert (target / "workspace" / "data" / "keep.txt").exists()
        print("PASS 5 失败回滚：新版本安装中断后自动还原旧版")
        print("ALL UPDATER TESTS PASSED")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
