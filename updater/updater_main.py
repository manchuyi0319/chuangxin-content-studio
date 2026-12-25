"""独立更新器（仅标准库）：被主程序以 `updater.exe --apply ...` 调用。

用法：
  updater.exe --apply <staged目录或zip> --target <安装目录> --rollback-dir <备份目录>
              --exe-name 创芯内容台.exe [--log <日志>] [--dry-run] [--no-restart]

保证：只替换白名单（app/、core/、_internal/、engine/、runtime/、创芯内容台.exe、updater.exe、version.json）；
      workspace/ 永不触碰；更新 engine/ 时保留各机器自己的 config.json 与 data/、devices/；失败自动回滚。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import datetime
from pathlib import Path

DIR_WHITELIST = ["app", "core", "_internal", "engine", "runtime"]
FILE_WHITELIST = ["updater.exe", "version.json"]
# engine/ 下属于「本机」的东西：更新时从旧版复制回新版目录（不随包覆盖）
ENGINE_PRESERVE = [
    "engine/maitian/config.json",
    "engine/maitian/config.json.bak",
    "engine/maitian/data",
    "engine/maitian/devices",
]


def log(path: str | None, msg: str) -> None:
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line)
    if path:
        try:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass


def ver_tuple(v: str) -> tuple:
    parts = []
    for p in str(v).replace("v", "").split("."):
        try:
            parts.append(int(p))
        except Exception:
            parts.append(0)
    return tuple((parts + [0, 0, 0])[:3])


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def prepare_source(apply_path: Path, tmp_dir: Path) -> tuple[Path, dict]:
    """返回 (staged 目录, update 元数据)，并完成校验。"""
    if apply_path.is_dir():
        staged = apply_path
        meta = json.loads((staged / "update.json").read_text(encoding="utf-8"))
        sha_file = staged / "files.sha256"
        if not sha_file.exists():
            raise RuntimeError("缺少 files.sha256")
        listed = {}
        for line in sha_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            d, rel = line.split(None, 1)
            listed[rel.lstrip("*").strip()] = d.lower()
        for rel, digest in listed.items():
            fp = staged / rel
            if not fp.exists() or sha256(fp) != digest:
                raise RuntimeError(f"校验失败：{rel}")
        return staged, meta
    if apply_path.is_file() and apply_path.suffix.lower() == ".zip":
        with zipfile.ZipFile(apply_path) as z:
            names = set(z.namelist())
            for req in ("update.json", "files.sha256"):
                if req not in names:
                    raise RuntimeError(f"包内缺少 {req}")
            meta = json.loads(z.read("update.json").decode("utf-8"))
            listed = {}
            for line in z.read("files.sha256").decode("utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                d, rel = line.split(None, 1)
                listed[rel.lstrip("*").strip()] = d.lower()
            for rel, digest in listed.items():
                if rel not in names:
                    raise RuntimeError(f"包内缺少 {rel}")
                if hashlib.sha256(z.read(rel)).hexdigest() != digest:
                    raise RuntimeError(f"校验失败：{rel}")
            staged = tmp_dir / "staged"
            staged.mkdir(parents=True, exist_ok=True)
            z.extractall(staged)
        return staged, meta
    raise RuntimeError(f"无法识别的更新源：{apply_path}")


def read_target_version(target: Path) -> str:
    vf = target / "version.json"
    if vf.exists():
        try:
            return str(json.loads(vf.read_text(encoding="utf-8")).get("version", "0.0.0"))
        except Exception:
            pass
    return "0.0.0"


def apply_update(staged: Path, meta: dict, target: Path, rollback_root: Path, exe_name: str, log_path: str | None, dry_run: bool) -> None:
    old_ver = read_target_version(target)
    new_ver = str(meta.get("version", "0.0.0"))
    if ver_tuple(new_ver) <= ver_tuple(old_ver):
        raise RuntimeError(f"版本未升高：{old_ver} → {new_ver}")
    log(log_path, f"准备更新：{old_ver} → {new_ver}（{target}）")

    dirs = [d for d in DIR_WHITELIST if (staged / d).is_dir()]
    files = [f for f in FILE_WHITELIST if (staged / f).exists()]
    if (staged / exe_name).exists() and exe_name not in files:
        files.append(exe_name)
    elif (staged / exe_name).exists():
        files.append(exe_name)
    files = list(dict.fromkeys(files))
    if not dirs and not files:
        raise RuntimeError("更新包内没有可替换的白名单内容")
    # 安全：绝不处理 workspace
    for d in dirs:
        if d == "workspace":
            raise RuntimeError(f"禁止替换目录：{d}")

    if dry_run:
        log(log_path, f"[dry-run] 旧版 {old_ver} → 新版 {new_ver}；将替换目录 {dirs}；文件 {files}；engine/ 与 workspace/ 保留")
        return

    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup = rollback_root / f"{old_ver}_{stamp}"
    backup.mkdir(parents=True, exist_ok=True)
    manifest = {"old_version": old_ver, "new_version": new_ver, "dirs": dirs, "files": files, "time": stamp}
    moved: list[str] = []
    copied: list[str] = []
    try:
        # 1) 备份（移动旧目录到 rollback）
        for d in dirs:
            src = target / d
            if src.exists():
                shutil.move(str(src), str(backup / d))
                manifest.setdefault("moved", []).append(d)
        for f in files:
            src = target / f
            if src.exists():
                (backup / f).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, backup / f)
                manifest["files_backup"] = manifest.get("files_backup", []) + [f]
        (backup / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        log(log_path, f"已备份旧版到 {backup}")

        # 2) 写入新版（只写白名单）
        for d in dirs:
            dst = target / d
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(staged / d, dst)
            copied.append(d)
        for f in files:
            dst = target / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            tmpf = dst.with_suffix(dst.suffix + ".new")
            shutil.copy2(staged / f, tmpf)
            os.replace(tmpf, dst)
            copied.append(f)
        # 2.5) engine/ 更新后，把旧版里的本机配置与采集数据复制回新版目录（备份目录保持完整便于回滚）
        preserved: list[str] = []
        if "engine" in dirs:
            for rel in ENGINE_PRESERVE:
                srcp = backup / rel
                if not srcp.exists():
                    continue
                dstp = target / rel
                try:
                    dstp.parent.mkdir(parents=True, exist_ok=True)
                    if srcp.is_dir():
                        if dstp.exists():
                            shutil.rmtree(dstp)
                        shutil.copytree(srcp, dstp)
                    else:
                        shutil.copy2(srcp, dstp)
                    preserved.append(rel)
                except Exception as e:  # noqa: BLE001
                    log(log_path, f"保留 {rel} 失败：{e}")
        if preserved:
            manifest["preserved"] = preserved
            try:
                (backup / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                pass
        log(log_path, f"已覆盖：{copied}" + (f"；保留本机配置/数据：{preserved}" if preserved else ""))

        # 3) 写状态
        state_path = target / "workspace" / "updates" / "state.json"
        state_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            st = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
        except Exception:
            st = {}
        st.update(
            status="applied",
            available="",
            applied=new_ver,
            applied_from=old_ver,
            applied_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            message=f"已更新到 v{new_ver}",
        )
        state_path.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
        log(log_path, f"更新完成：v{new_ver}")
    except Exception as e:  # noqa: BLE001
        log(log_path, f"更新失败，开始回滚：{type(e).__name__}: {e}")
        rollback(target, backup, manifest, log_path)
        raise


def rollback(target: Path, backup: Path, manifest: dict, log_path: str | None) -> None:
    for d in manifest.get("dirs", []):
        b = backup / d
        dst = target / d
        try:
            if dst.exists():
                shutil.rmtree(dst, ignore_errors=True)
            if b.exists():
                shutil.move(str(b), str(dst))
        except Exception as e:  # noqa: BLE001
            log(log_path, f"回滚目录失败 {d}: {e}")
    for f in manifest.get("files_backup", []):
        try:
            shutil.copy2(backup / f, target / f)
        except Exception as e:  # noqa: BLE001
            log(log_path, f"回滚文件失败 {f}: {e}")
    log(log_path, "已回滚到旧版")


def launch(target: Path, exe_name: str) -> None:
    exe = target / exe_name
    if exe.exists():
        try:
            subprocess.Popen([str(exe)], cwd=str(target), close_fds=True)
        except Exception:
            pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", required=True)
    ap.add_argument("--target", required=True)
    ap.add_argument("--rollback-dir", required=True)
    ap.add_argument("--exe-name", default="创芯内容台.exe")
    ap.add_argument("--log", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-restart", action="store_true")
    ap.add_argument("--notify-exit", action="store_true", help="主程序已被通知退出，稍等再覆盖文件")
    a = ap.parse_args()
    target = Path(a.target)
    logp = a.log or None
    tmp_dir = Path(tempfile.mkdtemp(prefix="cxupdate_"))
    try:
        if a.notify_exit:
            time.sleep(2.5)  # 等主程序退出、释放 exe 与 _internal 文件占用
        staged, meta = prepare_source(Path(a.apply), tmp_dir)
        log(logp, f"校验通过：v{meta.get('version')}（{meta.get('notes', '')[:60]}）")
        apply_update(staged, meta, target, Path(a.rollback_dir), a.exe_name, logp, a.dry_run)
        if not a.dry_run and not a.no_restart:
            launch(target, a.exe_name)
        return 0
    except Exception as e:  # noqa: BLE001
        log(logp, f"更新中止：{e}")
        return 1
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
