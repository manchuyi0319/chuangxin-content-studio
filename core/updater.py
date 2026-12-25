"""更新客户端：发现更新包 → 校验（update.json / files.sha256 / 版本单调）→ 暂存 → 调 updater.exe 覆盖。"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path

from . import __version__, db, paths

REQUIRED = ("update.json", "files.sha256")


def version_tuple(v: str) -> tuple:
    out = []
    for part in str(v).replace("v", "").split("."):
        try:
            out.append(int(part))
        except Exception:
            out.append(0)
    return tuple(out + [0, 0, 0])[:3]


def current_version() -> str:
    vf = paths.app_root() / "version.json"
    if vf.exists():
        try:
            return str(json.loads(vf.read_text(encoding="utf-8")).get("version") or __version__)
        except Exception:
            pass
    return __version__


def _state_path() -> Path:
    return paths.workspace() / "updates" / "state.json"


def load_state() -> dict:
    p = _state_path()
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"last_check": "", "status": "idle", "available": "", "message": "", "applied": ""}


def save_state(st: dict) -> None:
    p = _state_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def inspect_zip(zip_path: str | Path) -> dict:
    """读取包内 update.json 与 files.sha256，并逐文件校验；返回 {ok, version, min_version, notes, error}。"""
    p = Path(zip_path)
    try:
        with zipfile.ZipFile(p) as z:
            names = set(z.namelist())
            for req in REQUIRED:
                if req not in names:
                    return {"ok": False, "error": f"包内缺少 {req}"}
            meta = json.loads(z.read("update.json").decode("utf-8"))
            sha_text = z.read("files.sha256").decode("utf-8")
            listed = {}
            for line in sha_text.splitlines():
                line = line.strip()
                if not line:
                    continue
                parts = line.split(None, 1)
                if len(parts) != 2:
                    continue
                listed[parts[1].lstrip("*").strip()] = parts[0].lower()
            if not listed:
                return {"ok": False, "error": "files.sha256 为空"}
            for rel, digest in listed.items():
                if rel not in names:
                    return {"ok": False, "error": f"包内缺少文件：{rel}"}
                h = hashlib.sha256(z.read(rel)).hexdigest()
                if h != digest:
                    return {"ok": False, "error": f"文件校验失败：{rel}"}
            for name in names:
                if name.endswith("/") or name in ("update.json", "files.sha256"):
                    continue
                if name not in listed:
                    return {"ok": False, "error": f"包内有未列入清单的文件：{name}"}
            return {
                "ok": True,
                "version": str(meta.get("version", "")),
                "build": meta.get("build", ""),
                "min_version": str(meta.get("min_version", "0.0.0")),
                "paused": bool(meta.get("paused", False)),
                "notes": meta.get("notes", ""),
                "size_mb": round(p.stat().st_size / 1e6, 1),
            }
    except zipfile.BadZipFile:
        return {"ok": False, "error": "不是有效的 zip 包"}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def _candidate_zips(cfg: dict) -> list[Path]:
    dirs = [paths.workspace() / "updates" / "inbox"]
    src = (cfg.get("update", {}) or {}).get("source_dir") or ""
    if src:
        p = Path(src)
        if p.exists():
            dirs.append(p)
    out: list[Path] = []
    for d in dirs:
        if d.exists():
            out += sorted([f for f in d.glob("*.zip") if f.is_file()], key=lambda x: x.stat().st_mtime, reverse=True)
    return out


def check_update(cfg: dict, apply: bool = False) -> dict:
    """检查更新。apply=True 且环境允许时，暂存后交给 updater 应用。"""
    cur = current_version()
    st = load_state()
    st["last_check"] = db.now()
    cur_t = version_tuple(cur)
    best = None
    rejected = []
    for z in _candidate_zips(cfg):
        info = inspect_zip(z)
        if not info["ok"]:
            rejected.append({"file": z.name, "error": info["error"]})
            continue
        if info["paused"]:
            rejected.append({"file": z.name, "error": "发布者已暂停（paused）"})
            continue
        if version_tuple(info["version"]) <= cur_t:
            rejected.append({"file": z.name, "error": f"版本不高于当前（{info['version']}）"})
            continue
        if version_tuple(cur) < version_tuple(info.get("min_version") or "0.0.0"):
            rejected.append({"file": z.name, "error": f"当前 {cur} 低于最低兼容版 {info['min_version']}，需手工安装"})
            continue
        best = {"zip": str(z), "info": info}
        break
    if not best:
        st.update(status="idle", available="", message="已是最新版本")
        save_state(st)
        return {"ok": True, "status": "idle", "current": cur, "message": "已是最新版本", "rejected": rejected}
    info = best["info"]
    st.update(status="available", available=info["version"], message=f"发现新版本 v{info['version']}")
    save_state(st)
    out = {"ok": True, "status": "available", "current": cur, "version": info["version"], "notes": info.get("notes", ""),
           "zip": best["zip"], "rejected": rejected, "applied": False}
    if not apply:
        return out
    res = stage_and_apply(best["zip"], cfg)
    out.update(res)
    return out


def stage_and_apply(zip_path: str, cfg: dict | None = None) -> dict:
    """解压到 staged 目录并尝试启动 updater（打包态）；开发态只暂存。"""
    cfg = cfg or {}
    info = inspect_zip(zip_path)
    if not info.get("ok"):
        return {"ok": False, "error": info.get("error", "更新包无效")}
    staged = paths.workspace() / "updates" / "staged" / info["version"]
    if staged.exists():
        import shutil

        shutil.rmtree(staged, ignore_errors=True)
    staged.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(staged)
    target = paths.app_root()
    updater_exe = target / "updater.exe"
    exe_name = (cfg.get("app_name") or "创芯内容台") + ".exe"
    log_dir = paths.workspace() / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    pending = {
        "version": info["version"],
        "staged_dir": str(staged),
        "target_dir": str(target),
        "rollback_dir": str(paths.workspace() / "updates" / "rollback"),
        "exe_name": exe_name,
        "created_at": db.now(),
    }
    (paths.workspace() / "updates" / "pending.json").write_text(json.dumps(pending, ensure_ascii=False, indent=2), encoding="utf-8")

    if updater_exe.exists():
        cmd = [
            str(updater_exe),
            "--apply", str(staged),
            "--target", str(target),
            "--rollback-dir", pending["rollback_dir"],
            "--exe-name", exe_name,
            "--log", str(log_dir / "updater.log"),
        ]
        if paths.is_frozen():
            cmd.append("--notify-exit")  # 由 updater 结束当前进程并重启
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if hasattr(subprocess, "DETACHED_PROCESS") else 0
        subprocess.Popen(cmd, creationflags=flags, close_fds=True)
        st = load_state()
        st.update(status="staged", available=info["version"], message=f"v{info['version']} 已交给更新器，重启后生效")
        save_state(st)
        return {"ok": True, "applied": True, "staged": str(staged), "via": "updater.exe"}

    # 开发态：不覆盖源码，仅暂存并提示
    st = load_state()
    st.update(status="staged", available=info["version"], message=f"v{info['version']} 已校验并暂存（开发态不自动覆盖源码）")
    save_state(st)
    return {"ok": True, "applied": False, "staged": str(staged), "via": "dev-stage",
            "message": "已校验并暂存；开发态运行不自动覆盖源码，打包版会自动交给 updater.exe 覆盖并重启。"}


def simulate_apply(zip_path: str, target_dir: str, dry_run: bool = True) -> dict:
    """用 updater_main.py 对指定目录做一次应用/演练（不依赖打包环境）。"""
    script = paths.app_root() / "updater" / "updater_main.py"
    if not script.exists():
        return {"ok": False, "error": "缺少 updater_main.py"}
    cmd = [
        sys.executable, str(script), "--apply", zip_path, "--target", target_dir,
        "--rollback-dir", str(Path(target_dir) / "workspace" / "updates" / "rollback"),
        "--exe-name", "创芯内容台.exe", "--log", str(Path(target_dir) / "workspace" / "logs" / "updater.log"),
    ]
    if dry_run:
        cmd.append("--dry-run")
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
    return {"ok": p.returncode == 0, "code": p.returncode, "output": p.stdout.decode("utf-8", "replace")[-1200:]}


def state_for_ui(cfg: dict) -> dict:
    st = load_state()
    st["current"] = current_version()
    st["source_dir"] = (cfg.get("update", {}) or {}).get("source_dir", "")
    st["inbox"] = str(paths.workspace() / "updates" / "inbox")
    return st
