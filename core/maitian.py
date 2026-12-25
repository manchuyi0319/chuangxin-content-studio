"""麦田（mdldm-maitian）只读数据接入：初始化、登录引导、体检、只读采集、结果入库。

红线：只做只读采集（读取自己账号后台的作品数据），不发布、不模拟登录发布、不填表、不存平台密码。
采集结果写在麦田自己的 engine/maitian/data/hub.db，本模块负责把它映射进本应用的 metrics 表。
"""
from __future__ import annotations

import copy
import difflib
import json
import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import threading
import time
from pathlib import Path

from . import config as cfgmod
from . import db, engines, paths

PLATFORMS = [
    {"key": "douyin", "name": "抖音", "account": True, "login": True},
    {"key": "xhs", "name": "小红书", "account": True, "login": True},
    {"key": "bilibili", "name": "B站", "account": True, "login": True},
    {"key": "channels", "name": "视频号", "account": False, "login": True},
]
PLATFORM_NAMES = {"douyin": "抖音", "xhs": "小红书", "xiaohongshu": "小红书", "bilibili": "B站", "channels": "视频号", "shipinhao": "视频号"}
IMPORT_SOURCE_ACCOUNT = "maitian_account"
IMPORT_SOURCE_EPISODE = "maitian_episode"

_LOCK = threading.Lock()
_JOB: dict = {"running": False, "message": "", "started_at": "", "finished_at": "", "result": None, "error": "", "trigger": ""}


def _norm_dir(p: Path) -> str:
    return str(p).replace("\\", "/")


def plugin_dir(d: Path | None = None) -> Path:
    """内置的开源版「麦田发布助手」（Apache-2.0）解压目录。"""
    return (d or dir_of()) / "plugin"


def plugin_info(d: Path | None = None) -> dict:
    """发布助手是否随程序内置：present 表示 plugin/lib/publish.js 存在，active 表示配置已切到本地插件模式。"""
    d = d or dir_of()
    pdir = plugin_dir(d)
    ver = ""
    try:
        ver = str(json.loads((pdir / "manifest.json").read_text(encoding="utf-8")).get("version", "") or "")
    except Exception:
        pass
    present = (pdir / "lib" / "publish.js").exists()
    mode = ""
    try:
        mode = str(json.loads((d / "config.json").read_text(encoding="utf-8")).get("plugin", "") or "")
    except Exception:
        pass
    return {"present": present, "version": ver, "dir": _norm_dir(pdir), "config_mode": mode, "active": bool(present and mode == "local")}


def _patch_config_plugin(d: Path) -> bool:
    """把已存在的麦田 config.json 切到内置插件（本地）模式；没有内置插件时不动。返回是否改动了文件。"""
    pdir = plugin_dir(d)
    dst = d / "config.json"
    if not ((pdir / "lib" / "publish.js").exists() and dst.exists()):
        return False
    try:
        c = json.loads(dst.read_text(encoding="utf-8"))
    except Exception:
        return False
    want_dir = _norm_dir(pdir)
    if c.get("plugin") == "local" and _norm_dir(Path(c.get("pluginDir") or "")) == want_dir:
        return False
    c["plugin"] = "local"
    c["pluginDir"] = want_dir
    try:
        shutil.copy2(dst, dst.with_suffix(".json.bak"))
        dst.write_text(json.dumps(c, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except Exception:
        return False
    return True


def dir_of(cfg: dict | None = None) -> Path:
    """定位麦田源码目录：优先配置，其次程序目录/engine、workspace/engine。"""
    cfg = cfg or cfgmod.load_config()
    cands: list[Path] = []
    p = (cfg.get("engines", {}) or {}).get("maitian") or ""
    if p:
        cands.append(Path(p))
    cands += [
        paths.app_root() / "engine" / "maitian",
        paths.workspace() / "engine" / "maitian",
        paths.app_root().parent / "engine" / "maitian",
    ]
    for c in cands:
        try:
            if (c / "src" / "hub.mjs").exists():
                return c
        except Exception:
            continue
    # 没克隆也返回第一个候选位置，便于引导用户放到哪
    return cands[0] if cands else (paths.app_root() / "engine" / "maitian")


def _node(cfg: dict | None = None) -> str:
    """Node 运行时：优先随程序内置的 runtime/node（免安装），其次系统 PATH。"""
    return engines.node_bin(cfg)


def _node_version(cfg: dict | None = None) -> str:
    node = _node(cfg)
    if not node:
        return ""
    return engines.node_version(node)


def _browser_candidates() -> list[tuple[str, str]]:
    """专用浏览器候选：Chrome 优先，其次 Edge（同为 Chromium，支持同一调试端口协议）。"""
    out: list[tuple[str, str]] = []
    bases = [os.environ.get(e) for e in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    bases = [Path(b) for b in bases if b] + [Path(r"C:\Program Files")]
    for base in bases:
        out.append(("Chrome", str(base / "Google" / "Chrome" / "Application" / "chrome.exe")))
        out.append(("Edge", str(base / "Microsoft" / "Edge" / "Application" / "msedge.exe")))
    for name, cmd in (("Chrome", "chrome"), ("Chrome", "google-chrome"), ("Chrome", "chromium"), ("Edge", "msedge")):
        w = shutil.which(cmd)
        if w:
            out.append((name, w))
    return out


def _chrome_info() -> tuple[str, str]:
    """返回 (浏览器可执行文件路径, 浏览器类型 Chrome/Edge)。"""
    seen: set[str] = set()
    for kind, p in _browser_candidates():
        if p in seen:
            continue
        seen.add(p)
        try:
            if Path(p).exists():
                return p, kind
        except Exception:
            continue
    return "", ""


def _chrome() -> str:
    return _chrome_info()[0]


def _hub_env(d: Path) -> dict:
    env = os.environ.copy()
    env["MAITIAN_CONFIG"] = str(d / "config.json")
    return env


def _db_path(d: Path) -> Path:
    return d / "data" / "hub.db"


def _ro_conn(dbp: Path) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{dbp.as_posix()}?mode=ro", uri=True, timeout=10)
    con.row_factory = sqlite3.Row
    return con


def _tables(con: sqlite3.Connection) -> set[str]:
    try:
        return {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    except Exception:
        return set()


def status(cfg: dict | None = None) -> dict:
    """麦田接入状态（供「账号与数据源」页与卡片显示）。"""
    cfg = cfg or cfgmod.load_config()
    d = dir_of(cfg)
    dbp = _db_path(d)
    node = _node(cfg)
    chrome, chrome_kind = _chrome_info()
    info: dict = {
        "dir": _norm_dir(d),
        "cloned": (d / "src" / "hub.mjs").exists(),
        "node": node,
        "node_version": _node_version(cfg),
        "node_bundled": engines.node_is_bundled(node),
        "chrome": chrome,
        "chrome_kind": chrome_kind,
        "initialized": (d / "config.json").exists(),
        "db_exists": dbp.exists(),
        "db_path": _norm_dir(dbp),
        "platforms": [],
        "counts": {"account_videos": 0, "episodes": 0, "episode_metrics": 0, "traffic_days": 0},
        "last_collect": "",
        "metrics_day": "",
        "import": {},
        "plugin": plugin_info(d),
        "ready": False,
        "mode": "兜底",
        "error": "",
    }
    try:
        imp = db.kv_get("maitian_import", "")
        if imp:
            info["import"] = json.loads(imp)
    except Exception:
        info["import"] = {}
    logins: dict[str, dict] = {}
    states: dict[str, dict] = {}
    if info["db_exists"]:
        try:
            con = _ro_conn(dbp)
            tables = _tables(con)
            meta: dict[str, str] = {}
            if "meta" in tables:
                for r in con.execute("SELECT key, value FROM meta"):
                    meta[r["key"]] = r["value"]
            if "account_videos" in tables:
                info["counts"]["account_videos"] = con.execute("SELECT COUNT(*) n FROM account_videos WHERE active=1").fetchone()["n"]
                r = con.execute("SELECT MAX(collected_at) m FROM account_videos").fetchone()
                info["last_collect"] = (r["m"] or "") if r else ""
            if "episodes" in tables:
                info["counts"]["episodes"] = con.execute("SELECT COUNT(*) n FROM episodes").fetchone()["n"]
            if "metrics" in tables:
                info["counts"]["episode_metrics"] = con.execute("SELECT COUNT(*) n FROM metrics").fetchone()["n"]
                r = con.execute("SELECT MAX(collected_at) m FROM metrics").fetchone()
                if r and r["m"] and r["m"] > info["last_collect"]:
                    info["last_collect"] = r["m"]
            if "account_traffic_daily" in tables:
                info["counts"]["traffic_days"] = con.execute("SELECT COUNT(*) n FROM account_traffic_daily").fetchone()["n"]
            if "account_traffic_state" in tables:
                for r in con.execute("SELECT platform, synced_at, count, error FROM account_traffic_state"):
                    states[r["platform"]] = dict(r)
            for k, v in meta.items():
                m = re.match(r"^login:([a-z]+)$", k)
                if m:
                    logins[m.group(1)] = {"state": v, "day": meta.get(f"loginDay:{m.group(1)}", "")}
            info["metrics_day"] = meta.get("metricsDay", "") or meta.get("metricsCutoffDay", "")
            con.close()
        except Exception as e:  # noqa: BLE001
            info["error"] = f"读取麦田数据库失败：{e}"
    for p in PLATFORMS:
        st = states.get(p["key"], {})
        lg = logins.get(p["key"], {})
        info["platforms"].append({
            "key": p["key"],
            "name": p["name"],
            "account": p["account"],
            "login_supported": p["login"],
            "login": lg.get("state", ""),
            "login_day": lg.get("day", ""),
            "synced_at": st.get("synced_at", "") or "",
            "count": int(st.get("count") or 0),
            "error": st.get("error", "") or "",
        })
    info["ready"] = bool(info["cloned"] and info["initialized"] and node)
    info["mode"] = "开源" if info["ready"] else "兜底"
    return info


# ------------------------------ 配置初始化 / 命令执行 ------------------------------

def ensure_setup(cfg: dict | None = None) -> dict:
    """首次启动自动就绪：有麦田源码但没 config.json 时自动生成只读采集配置，并切到内置发布助手。

    让同事拿到程序即可用，不需要先手点「初始化麦田配置」。已存在配置时只做插件模式补丁。
    """
    cfg = cfg or cfgmod.load_config()
    d = dir_of(cfg)
    if not (d / "src" / "hub.mjs").exists():
        return {"ok": False, "skipped": True, "reason": "缺少 engine/maitian"}
    if not (d / "config.json").exists():
        res = init_config(cfg, force=False)
        res["created"] = bool(res.get("ok"))
        return res
    patched = _patch_config_plugin(d)
    return {"ok": True, "already": True, "patched": patched, "created": False}


def init_config(cfg: dict | None = None, force: bool = False) -> dict:
    """生成一份适合本应用（只读采集、不开自动发布、不配外站）的麦田 config.json。"""
    cfg = cfg or cfgmod.load_config()
    d = dir_of(cfg)
    example = d / "config.example.json"
    dst = d / "config.json"
    if not example.exists():
        return {"ok": False, "error": f"找不到麦田源码（{d}）"}
    if dst.exists() and not force:
        patched = _patch_config_plugin(d)
        msg = "麦田配置已存在" + ("（已切换到内置发布助手）" if patched else "")
        return {"ok": True, "already": True, "patched": patched, "message": msg}
    try:
        ex = json.loads(example.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"读取示例配置失败：{e}"}
    # 重写时保留已有网页口令，避免已保存的书签失效
    old_key = ""
    if dst.exists():
        try:
            old_key = str((json.loads(dst.read_text(encoding="utf-8")).get("web") or {}).get("key") or "")
        except Exception:
            old_key = ""
    for k in ("feishuWebhook", "site", "board", "tunnel", "nasUrl", "xHandle", "pluginDir", "extensionId"):
        ex.pop(k, None)
    profile = paths.workspace() / "maitian" / "chrome-profile"
    projects = paths.workspace() / "maitian" / "publish-projects"
    projects.mkdir(parents=True, exist_ok=True)
    local_plugin = (plugin_dir(d) / "lib" / "publish.js").exists()
    ex.update({
        "name": "麦田（创芯内容台 · 只读采集）",
        "plugin": "local" if local_plugin else "store",
        "driver": "direct",
        "learnLinks": False,
        "chromePort": 9333,
        "chromeProfile": _norm_dir(profile),
        "rootPath": _norm_dir(projects),
        "disabled": ["youtube", "x", "instagram", "threads", "zsz", "kuaishou", "zhihu", "wechat"],
        "batches": [["douyin", "bilibili"], ["xhs", "channels"]],
        "auto": [],
        "manual": ["douyin", "xhs", "bilibili", "channels"],
        "keepAlive": [],
        "accountTrafficAuto": False,
        "web": {"port": 8787, "host": "127.0.0.1", "key": old_key or secrets.token_urlsafe(12)},
    })
    if local_plugin:
        ex["pluginDir"] = _norm_dir(plugin_dir(d))
    try:
        if dst.exists():
            shutil.copy2(dst, dst.with_suffix(".json.bak"))
        dst.write_text(json.dumps(ex, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"写入配置失败：{e}"}
    tip = "内置发布助手（本地插件，免装扩展）" if local_plugin else "商店版发布助手（需在专用 Chrome 里手动安装一次）"
    return {"ok": True, "already": False, "message": f"麦田配置已生成（只读采集模式，已停用海外平台与自动发布；{tip}）", "path": _norm_dir(dst)}


def _preflight(cfg: dict) -> tuple[Path, str, str] | None:
    d = dir_of(cfg)
    node = _node(cfg)
    if not (d / "src" / "hub.mjs").exists():
        return None
    if not node:
        return None
    return d, node, ""


def _err_brief(text: str, limit: int = 240) -> str:
    """把 Node / CLI 的堆栈输出压成一行可读错误（优先 Error / 未登录 等关键行）。"""
    lines = [l.strip() for l in str(text or "").splitlines() if l.strip()]
    for l in lines:
        if re.search(r"(Error|ERR_|错误|失败|未找到|未登录|过期)", l):
            return l[:limit]
    return (lines[-1] if lines else "")[:limit] or "未知错误"


def run_hub(cfg: dict, args: list[str], timeout: int = 600) -> dict:
    cfg = cfg or cfgmod.load_config()
    d = dir_of(cfg)
    node = _node(cfg)
    if not (d / "src" / "hub.mjs").exists():
        return {"ok": False, "error": f"找不到麦田源码目录：{d}（需要把 engine/maitian 放到程序目录下）"}
    if not node:
        return {"ok": False, "error": "未检测到 Node 运行时（程序自带 runtime/node 缺失，或未安装 Node ≥ 22.5）"}
    if not (d / "config.json").exists():
        auto = ensure_setup(cfg)
        if not auto.get("ok"):
            return {"ok": False, "error": "麦田尚未初始化：请在「账号与数据源」点「初始化麦田配置」"}
    rc, out = engines.run([node, "src/hub.mjs", *args], timeout=timeout, cwd=str(d), env=_hub_env(d))
    tail = out.strip()[-1200:]
    ok = rc == 0
    return {"ok": ok, "rc": rc, "output": tail, "error": "" if ok else (_err_brief(out) or f"退出码 {rc}")}


def doctor(cfg: dict, only: str = "") -> dict:
    args = ["doctor"]
    if only:
        args += ["--only", only]
    return run_hub(cfg, args, timeout=300)


def login(cfg: dict, only: str = "") -> dict:
    args = ["login"]
    if only:
        args += ["--only", only]
    res = run_hub(cfg, args, timeout=120)
    if res.get("ok"):
        res["message"] = "已打开专用 Chrome 登录页：请在该浏览器里扫码/登录各平台，完成后回来点「体检登录态」"
    return res


# ------------------------------ 只读采集（后台线程） ------------------------------

def job_state() -> dict:
    with _LOCK:
        return copy.deepcopy(_JOB)


def _set_job(**kw) -> None:
    with _LOCK:
        _JOB.update(kw)


def collect_async(cfg: dict | None = None, trigger: str = "manual") -> dict:
    """后台执行：doctor（可选）→ metrics-accounts（账号作品只读采集）→ metrics（已发作品）→ 导入本应用。"""
    cfg = cfg or cfgmod.load_config()
    with _LOCK:
        if _JOB.get("running"):
            return {"ok": False, "error": "麦田采集正在进行中"}
        _JOB.clear()
        _JOB.update({"running": True, "message": "准备采集（只读）…", "started_at": db.now(), "finished_at": "", "result": None, "error": "", "trigger": trigger})

    def _runner():
        steps = []
        try:
            pre = _preflight(cfg)
            if not pre:
                raise RuntimeError("麦田未就绪：缺少 engine/maitian 源码或 Node 运行时")
            d, node, _ = pre
            if not (d / "config.json").exists():
                raise RuntimeError("麦田尚未初始化配置")
            _set_job(message="采集账号作品数据（抖音 / 小红书 / B站，只读）…")
            r1 = run_hub(cfg, ["metrics-accounts"], timeout=900)
            steps.append({"name": "账号作品采集", "ok": r1.get("ok"), "output": (r1.get("output") or r1.get("error") or "")[-600:]})
            _set_job(message="采集已登记作品的播放与互动…")
            r2 = run_hub(cfg, ["metrics"], timeout=600)
            steps.append({"name": "已发作品采集", "ok": r2.get("ok"), "output": (r2.get("output") or r2.get("error") or "")[-600:]})
            _set_job(message="写入本应用数据看板…")
            imp = import_metrics(cfg)
            steps.append({"name": "入库", "ok": imp.get("ok"), "output": json.dumps({k: imp.get(k) for k in ("account_rows", "episode_rows", "matched", "error") if imp.get(k) is not None}, ensure_ascii=False)})
            ok_any = bool(r1.get("ok") or r2.get("ok") or imp.get("ok"))
            err_parts = [s["name"] + "：" + _err_brief(s.get("output") or "") for s in steps if not s["ok"]]
            result = {"ok": ok_any and imp.get("ok", False), "steps": steps, "import": imp, "error": "；".join(err_parts)[-500:] if not (r1.get("ok") and r2.get("ok")) else ""}
            _set_job(result=result, error="" if result["ok"] else result["error"], message="采集完成" if result["ok"] else "采集完成（部分平台失败）", finished_at=db.now(), running=False)
            db.kv_set("maitian_last_collect", db.now())
        except Exception as e:  # noqa: BLE001
            msg = f"{type(e).__name__}: {e}"
            _set_job(result={"ok": False, "steps": steps, "error": msg}, error=msg, message="采集失败：" + msg[:80], finished_at=db.now(), running=False)
        finally:
            with _LOCK:
                _JOB["running"] = False

    threading.Thread(target=_runner, name="cx-maitian", daemon=True).start()
    return {"ok": True, "started": True}


# ------------------------------ 数据入库 ------------------------------

def _ensure_metric_columns() -> None:
    cols = {r["name"] for r in db.q("PRAGMA table_info(metrics)")}
    if "source" not in cols:
        db.ex("ALTER TABLE metrics ADD COLUMN source TEXT DEFAULT 'csv'")
    if "external_id" not in cols:
        db.ex("ALTER TABLE metrics ADD COLUMN external_id TEXT DEFAULT ''")


def _match_content(title: str, contents: list[dict]) -> int:
    """把平台作品标题与本地内容标题做模糊匹配，匹配上则挂到 content_id 便于单条复盘。"""
    if not title:
        return 0
    t = re.sub(r"[\s#【】\[\]（）()「」《》·\-—|｜!！?？，,。.：:；;\"']", "", str(title)).lower()
    if len(t) < 4:
        return 0
    best_id, best = 0, 0.0
    for c in contents:
        ct = re.sub(r"[\s#【】\[\]（）()「」《》·\-—|｜!！?？，,。.：:；;\"']", "", str(c.get("title") or "")).lower()
        if len(ct) < 4:
            continue
        if t == ct:
            return int(c["id"])
        if len(ct) >= 6 and (ct in t or t in ct):
            r = 0.85
        else:
            r = difflib.SequenceMatcher(None, t[:40], ct[:40]).ratio()
        if r > best:
            best, best_id = r, int(c["id"])
    return best_id if best >= 0.55 else 0


def import_metrics(cfg: dict | None = None, db_path: str | None = None) -> dict:
    """把麦田 hub.db 里的账号作品与已发作品数据导入本应用 metrics 表（幂等，可反复执行）。"""
    cfg = cfg or cfgmod.load_config()
    d = dir_of(cfg)
    dbp = Path(db_path) if db_path else _db_path(d)
    if not dbp.exists():
        return {"ok": False, "error": "还没有麦田采集数据：先点「立即采集（只读）」或完成一次采集"}
    _ensure_metric_columns()
    now = db.now()
    con = _ro_conn(dbp)
    tables = _tables(con)
    contents = db.q("SELECT id, day, title FROM contents")
    n_account = n_episode = matched = 0
    try:
        if "account_videos" in tables:
            rows = con.execute(
                "SELECT platform, id, title, url, published_at, views, likes, comments, favorites, shares, collected_at "
                "FROM account_videos WHERE active=1"
            ).fetchall()
            for r in rows:
                pf = "xiaohongshu" if r["platform"] in ("xhs", "xiaohongshu") else ("shipinhao" if r["platform"] == "channels" else r["platform"])
                day = str(r["published_at"] or r["collected_at"] or now)[:10]
                cid = _match_content(r["title"] or "", contents)
                if cid:
                    matched += 1
                ext = f"av:{r['platform']}:{r['id']}"
                db.ex("DELETE FROM metrics WHERE source=? AND external_id=?", (IMPORT_SOURCE_ACCOUNT, ext))
                db.ex(
                    "INSERT INTO metrics(content_id, day, platform, title, plays, likes, comments, saves, leads, collected_at, source, external_id) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (cid, day, pf, (r["title"] or "")[:200], int(r["views"] or 0), int(r["likes"] or 0), int(r["comments"] or 0),
                     int(r["favorites"] or 0), 0, r["collected_at"] or now, IMPORT_SOURCE_ACCOUNT, ext),
                )
                n_account += 1
        if "metrics" in tables:
            ep_names = {}
            if "episodes" in tables:
                for e in con.execute("SELECT id, name FROM episodes"):
                    ep_names[e["id"]] = e["name"] or ""
            rows = con.execute("SELECT day, episode_id, platform, views, likes, comments, favorites, shares, collected_at FROM metrics").fetchall()
            for r in rows:
                ep_name = ep_names.get(r["episode_id"]) or str(r["episode_id"])
                pf = "xiaohongshu" if r["platform"] in ("xhs", "xiaohongshu") else ("shipinhao" if r["platform"] == "channels" else r["platform"])
                cid = _match_content(ep_name, contents)
                if cid:
                    matched += 1
                ext = f"ep:{r['episode_id']}:{r['platform']}"
                db.ex("DELETE FROM metrics WHERE source=? AND external_id=?", (IMPORT_SOURCE_EPISODE, ext))
                db.ex(
                    "INSERT INTO metrics(content_id, day, platform, title, plays, likes, comments, saves, leads, collected_at, source, external_id) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (cid, str(r["day"] or now)[:10], pf, ep_name[:200], int(r["views"] or 0), int(r["likes"] or 0),
                     int(r["comments"] or 0), int(r["favorites"] or 0), 0, r["collected_at"] or now, IMPORT_SOURCE_EPISODE, ext),
                )
                n_episode += 1
    except Exception as e:  # noqa: BLE001
        try:
            con.close()
        except Exception:
            pass
        return {"ok": False, "error": f"读取麦田数据失败：{e}"}
    try:
        con.close()
    except Exception:
        pass
    info = {"ok": True, "account_rows": n_account, "episode_rows": n_episode, "matched": matched,
            "total": n_account + n_episode, "at": now}
    db.kv_set("maitian_import", json.dumps(info, ensure_ascii=False))
    return info
