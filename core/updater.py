"""更新客户端：发现更新包（GitHub Releases 在线 / 共享目录 / 收件箱）→ 校验 → 暂存 → 调 updater.exe 覆盖。"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

from . import __version__, db, paths

REQUIRED = ("update.json", "files.sha256")
GITHUB_API = "https://api.github.com"
DEFAULT_REPO = "manchuyi0319/chuangxin-content-studio"
ONLINE_MIN_INTERVAL = 600  # 后台自动在线检查节流（秒），避免频繁调用 GitHub API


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


def _http_json(url: str, timeout: int = 15) -> dict:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": f"chuangxin-content-studio/{__version__}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8") or "{}")


def github_latest(cfg: dict) -> dict:
    """查询 GitHub Releases 最新正式版（公开仓库无需登录）。返回 {ok, version, notes, download_url, ...}。"""
    u = (cfg or {}).get("update", {}) or {}
    if not u.get("github_check", True):
        return {"ok": False, "skipped": "disabled"}
    repo = str(u.get("github_repo") or DEFAULT_REPO).strip().strip("/")
    if "/" not in repo:
        return {"ok": False, "skipped": "no-repo"}
    try:
        data = _http_json(f"{GITHUB_API}/repos/{repo}/releases/latest")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {"ok": False, "error": "仓库或 Release 不存在（404）"}
        if e.code == 403:
            return {"ok": False, "error": "GitHub API 访问受限（403，稍后再试）"}
        return {"ok": False, "error": f"GitHub API {e.code}"}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"{type(e).__name__}: {e}"[:160]}
    tag = str(data.get("tag_name") or "").strip()
    version = tag.lstrip("vV")
    if not tag or not re.match(r"^\d+(\.\d+){1,3}$", version):
        return {"ok": False, "error": f"Release 版本号无法识别：{tag or '空'}"}
    assets = [
        a for a in (data.get("assets") or [])
        if str(a.get("name", "")).lower().endswith(".zip") and a.get("browser_download_url")
    ]

    def _rank(a: dict) -> tuple:
        n = str(a.get("name", "")).lower()
        is_installer = 1 if ("installer" in n or "安装" in n) else 0
        return (is_installer, 0 if n.startswith("chuangxin-content-studio") else 1, 0 if "win64" in n else 1, -int(a.get("size") or 0))

    assets.sort(key=_rank)
    asset = assets[0] if assets else None
    return {
        "ok": True,
        "repo": repo,
        "tag": tag,
        "version": version,
        "notes": str(data.get("body") or "")[:2000],
        "html_url": data.get("html_url") or f"https://github.com/{repo}/releases",
        "download_url": asset.get("browser_download_url") if asset else "",
        "asset_name": asset.get("name") if asset else "",
        "asset_size": int(asset.get("size") or 0) if asset else 0,
    }


def _download(url: str, dest: Path, timeout: int = 900) -> int:
    """流式下载更新包到 dest（先写 .part，完成后再改名）。"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": f"chuangxin-content-studio/{__version__}"})
    total = 0
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r, tmp.open("wb") as f:
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                total += len(chunk)
        os.replace(tmp, dest)
        return total
    except Exception:
        try:
            tmp.unlink(missing_ok=True)
        except Exception:
            pass
        raise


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


def _github_candidate(gh: dict, apply: bool, state: dict) -> tuple[dict | None, str]:
    """把 GitHub Release 信息变成更新候选；apply=True 时下载并校验更新包。"""
    ver = str(gh.get("version") or "")
    zp = paths.workspace() / "updates" / "inbox" / f"github-v{ver}.zip"
    if zp.exists():
        info = inspect_zip(zp)
        if info.get("ok") and version_tuple(info.get("version", "")) == version_tuple(ver):
            info["notes"] = gh.get("notes", "") or info.get("notes", "")
            return {"zip": str(zp), "info": info, "source": "github"}, ""
        try:
            zp.unlink()
        except Exception:
            pass
    if not apply:
        return {
            "zip": str(zp),
            "info": {
                "ok": True,
                "version": ver,
                "notes": gh.get("notes", ""),
                "pending_download": True,
                "size_mb": round(float(gh.get("asset_size") or 0) / 1e6, 1),
            },
            "source": "github",
        }, ""
    url = gh.get("download_url") or ""
    if not url:
        return None, "该 Release 未附带 zip 更新包"
    state.update(status="downloading", available=ver, message=f"正在下载 v{ver}…", notes=gh.get("notes", ""))
    save_state(state)
    try:
        _download(url, zp)
    except Exception as e:  # noqa: BLE001
        return None, f"下载失败：{type(e).__name__}: {e}"[:160]
    info = inspect_zip(zp)
    if not info.get("ok"):
        try:
            zp.unlink()
        except Exception:
            pass
        return None, "更新包校验失败：" + str(info.get("error"))
    if version_tuple(info.get("version", "")) != version_tuple(ver):
        return None, f"更新包版本（{info.get('version')}）与 Release（{ver}）不一致"
    info["notes"] = gh.get("notes", "") or info.get("notes", "")
    return {"zip": str(zp), "info": info, "source": "github"}, ""


def check_update(cfg: dict, apply: bool = False, force_online: bool = False) -> dict:
    """检查更新：本地/共享目录更新包 + GitHub Releases 在线最新版。apply=True 且环境允许时暂存并交给 updater 覆盖。"""
    cur = current_version()
    st = load_state()
    st["last_check"] = db.now()
    cur_t = version_tuple(cur)
    best = None
    rejected = []
    # 1) 本地 / 共享目录更新包（手工投放、共享盘）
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
        best = {"zip": str(z), "info": info, "source": "local"}
        break

    # 2) GitHub Releases 在线检查（按间隔节流，手动检查 force_online=True 立即请求；失败时复用上次结果）
    gh = None
    online_error = ""
    now_ts = time.time()
    last_online = float(st.get("last_online_ts") or 0)
    if force_online or now_ts - last_online >= ONLINE_MIN_INTERVAL:
        r = github_latest(cfg)
        if r.get("ok"):
            st["last_online_ts"] = now_ts
            st["last_online_at"] = db.now()
            st["online"] = dict(r, at=now_ts)
            st.pop("online_error", None)
            gh = r
        elif r.get("skipped"):
            gh = None
        else:
            online_error = str(r.get("error") or "在线检查失败")
            st["last_online_ts"] = now_ts
            st["last_online_at"] = db.now()
            st["online_error"] = online_error
    else:
        cached = st.get("online") or {}
        if cached.get("version") and now_ts - float(cached.get("at") or 0) <= 86400:
            gh = cached

    if gh and gh.get("version") and version_tuple(gh["version"]) > cur_t:
        if best is None or version_tuple(gh["version"]) > version_tuple(best["info"]["version"]):
            cand, derr = _github_candidate(gh, apply, st)
            if cand is not None:
                best = cand
            else:
                online_error = derr or online_error
                if best is None:
                    try:
                        st.pop("online", None)  # 包缺失/校验失败，下次重新检查
                    except Exception:
                        pass

    if not best:
        if online_error and not (gh and gh.get("version")):
            st.update(status="error", available="", message=f"检查更新失败：{online_error}", notes="")
            save_state(st)
            return {"ok": False, "status": "error", "current": cur, "message": f"检查更新失败：{online_error}",
                    "online_error": online_error, "rejected": rejected}
        if online_error and best is None and gh and version_tuple(gh.get("version") or "0.0.0") > cur_t:
            st.update(status="error", available="", message=f"更新失败：{online_error}", notes="")
            save_state(st)
            return {"ok": False, "status": "error", "current": cur, "message": f"更新失败：{online_error}",
                    "online_error": online_error, "rejected": rejected}
        st.update(status="idle", available="", message="已是最新版本", notes="")
        save_state(st)
        return {"ok": True, "status": "idle", "current": cur, "message": "已是最新版本", "rejected": rejected,
                "online_error": online_error, "source": "github" if gh else "local"}
    info = best["info"]
    st.update(status="available", available=info["version"], message=f"发现新版本 v{info['version']}", notes=info.get("notes", ""),
              source=best.get("source", "local"))
    save_state(st)
    out = {"ok": True, "status": "available", "current": cur, "version": info["version"], "notes": info.get("notes", ""),
           "zip": best["zip"], "source": best.get("source", "local"), "rejected": rejected, "applied": False}
    if not apply:
        return out
    if info.get("pending_download") or not Path(best["zip"]).exists():
        st.update(status="error", available="", message="更新包尚未下载完成，请重试", notes="")
        save_state(st)
        return {"ok": False, "error": "更新包尚未下载完成，请重试", "status": "error"}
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
        # 注意：不能直接运行目标目录里的 updater.exe —— Windows 下运行中的 exe 无法被自身覆盖（WinError 5）。
        # 先把更新器复制到 workspace\updates\updater_run.exe 再运行，目标目录的 updater.exe 就处于可替换状态。
        runner = paths.workspace() / "updates" / "updater_run.exe"
        try:
            runner.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(updater_exe, runner)
        except Exception:
            runner = paths.workspace() / "updates" / f"updater_run_{int(time.time())}.exe"
            shutil.copy2(updater_exe, runner)
        cmd = [
            str(runner),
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
    u = (cfg.get("update", {}) or {})
    st["current"] = current_version()
    st["source_dir"] = u.get("source_dir", "")
    st["inbox"] = str(paths.workspace() / "updates" / "inbox")
    st["github_repo"] = u.get("github_repo") or DEFAULT_REPO
    st["github_check"] = bool(u.get("github_check", True))
    st["latest_online"] = str((st.get("online") or {}).get("version") or "")
    st["online_at"] = st.get("last_online_at", "")
    return st
