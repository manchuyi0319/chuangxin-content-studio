"""给桌面界面（pywebview JS 桥 / 开发态 HTTP 桥）暴露的全部 API 方法。"""
from __future__ import annotations

import ctypes
import os
import platform
import shutil
import sys
import webbrowser
from datetime import datetime, timedelta
from pathlib import Path

from . import APP_NAME, __version__
from . import config as cfgmod
from . import db, engines, materials, media_server, metrics, packer, paths, pipeline, qc, scheduler, scripts, topics, updater

TYPE_NAMES = {"clip": "真实素材切片", "theme": "主题成片", "card": "小红书图文卡"}


def _open_path(p: str | Path) -> bool:
    try:
        os.startfile(str(p))  # type: ignore[attr-defined]
        return True
    except Exception:
        return False


def _set_clipboard(text: str) -> bool:
    try:
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        kernel32.GlobalAlloc.restype = ctypes.c_void_p
        kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        user32.SetClipboardData.restype = ctypes.c_void_p
        user32.SetClipboardData.argtypes = [wintypes.UINT, ctypes.c_void_p]
        ok = False
        for _ in range(10):
            if user32.OpenClipboard(None):
                ok = True
                break
            import time

            time.sleep(0.05)
        if not ok:
            return False
        user32.EmptyClipboard()
        data = (text + "\0").encode("utf-16-le")
        h = kernel32.GlobalAlloc(0x0002, len(data))
        p = kernel32.GlobalLock(h)
        ctypes.memmove(p, data, len(data))
        kernel32.GlobalUnlock(h)
        user32.SetClipboardData(13, h)
        user32.CloseClipboard()
        return True
    except Exception:
        return False


def _tk_dialog(kind: str, title: str, filetypes=None) -> str:
    """弹出系统文件/目录选择框（点击时才创建 Tk，避免线程问题）。"""
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        try:
            if kind == "dir":
                p = filedialog.askdirectory(title=title)
            else:
                p = filedialog.askopenfilename(title=title, filetypes=filetypes or [("所有文件", "*.*")])
        finally:
            root.destroy()
        return p or ""
    except Exception:
        return ""


class Api:
    def __init__(self) -> None:
        self._window = None
        self._tray = None
        db.init_db()
        media_server.start_media_server()
        # 启动即扫描一次素材（幂等，增量）
        try:
            materials.scan(cfgmod.load_config())
        except Exception:
            pass

    # ---------------- 公共拼装 ----------------

    def _public_config(self, cfg: dict) -> dict:
        out = dict(cfg)
        llm = dict(cfg.get("llm", {}))
        llm["has_key"] = bool(llm.get("api_key"))
        llm["api_key"] = "********" if llm.get("api_key") else ""
        out["llm"] = llm
        vis = dict(cfg.get("visual", {}))
        vis["has_key"] = bool(vis.get("api_key"))
        vis["api_key"] = "********" if vis.get("api_key") else ""
        out["visual"] = vis
        return out

    def _content_ui(self, row: dict) -> dict:
        copy = db.jloads(row.get("copy_json") or "{}", {})
        cards = db.jloads(row.get("cards_json") or "[]", [])
        qc_data = db.jloads(row.get("qc_json") or "{}", {})
        r = dict(row)
        r.pop("copy_json", None)
        r.pop("cards_json", None)
        r.pop("qc_json", None)
        r["type_name"] = TYPE_NAMES.get(row.get("type", "theme"), "内容")
        r["copy"] = copy
        r["cards"] = [{"path": rel, "url": media_server.media_url(rel)} for rel in cards]
        r["video_url"] = media_server.media_url(row.get("video_path") or "")
        r["cover_url"] = media_server.media_url(row.get("cover_path") or "")
        r["qc"] = qc_data
        r["pack_rel"] = f"outbox/{row['day']}/c{row['id']:04d}/发布包.md"
        r["platform_meta"] = {k: {"name": v["name"], "title_max": v["title_max"], "publish_url": v["publish_url"], "ai_tip": v["ai_tip"]} for k, v in cfgmod.PLATFORMS.items()}
        r["platforms"] = db.jloads(row.get("platforms") or "[]", ["douyin", "shipinhao", "xiaohongshu"])
        return r

    def _today_contents(self, day: str) -> list[dict]:
        rows = db.q("SELECT * FROM contents WHERE day=? ORDER BY slot", (day,))
        return [self._content_ui(r) for r in rows]

    # ---------------- 启动与首页 ----------------

    def bootstrap(self) -> dict:
        cfg = cfgmod.load_config()
        day = db.today()
        emap = engines.engine_map(cfg)
        return {
            "app": {
                "name": cfg.get("app_name", APP_NAME),
                "company": cfg.get("company", ""),
                "version": __version__,
                "current_version": updater.current_version(),
                "day": day,
                "weekday": ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][datetime.now().weekday()],
                "media_base": media_server.media_base(),
                "workspace": str(workspace_path()) if False else str(Path(paths.workspace())),
                "app_root": str(paths.app_root()),
                "frozen": paths.is_frozen(),
            },
            "summary": metrics.summary(),
            "engines": list(emap.values()),
            "engine_modes": {k: {"ready": v["ready"], "mode": v["mode"], "note": v["note"]} for k, v in emap.items()},
            "update": updater.state_for_ui(cfg),
            "pipeline": pipeline.snapshot(),
            "config_public": self._public_config(cfg),
        }

    def today(self) -> dict:
        day = db.today()
        return {"day": day, "contents": self._today_contents(day), "summary": metrics.summary()}

    def calendar(self, days: int = 14) -> dict:
        days = max(1, min(60, int(days)))
        start = (datetime.now() - timedelta(days=days - 1)).strftime("%Y-%m-%d")
        rows = db.q("SELECT id, day, slot, type, biz, title, status, qc_passed, cover_path, published_at FROM contents WHERE day>=? ORDER BY day DESC, slot ASC", (start,))
        by_day: dict[str, list] = {}
        for r in rows:
            r["type_name"] = TYPE_NAMES.get(r["type"], "内容")
            r["cover_url"] = media_server.media_url(r.get("cover_path") or "")
            by_day.setdefault(r["day"], []).append(r)
        out = []
        for i in range(days):
            d = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
            out.append({"day": d, "weekday": ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][datetime.strptime(d, "%Y-%m-%d").weekday()], "items": by_day.get(d, [])})
        return {"days": out, "today": db.today()}

    # ---------------- 流水线 ----------------

    def run_pipeline(self, force: bool = True) -> dict:
        day = db.today()
        if pipeline.snapshot().get("running"):
            return {"ok": False, "error": "流水线正在运行中"}
        if not force:
            n = db.one("SELECT COUNT(*) n FROM contents WHERE day=?", (day,))["n"]
            if n:
                return {"ok": True, "skipped": True, "message": "今日已有内容"}
        res = pipeline.start(day=day, force=bool(force), trigger="manual")
        if res.get("ok"):
            db.kv_set("auto_day", day) if not force else None
        return res

    def pipeline_status(self) -> dict:
        return {"pipeline": pipeline.snapshot(), "summary": metrics.summary()}

    # ---------------- 发布台动作 ----------------

    def mark_published(self, cid: int) -> dict:
        c = db.one("SELECT * FROM contents WHERE id=?", (cid,))
        if not c:
            return {"ok": False, "error": "内容不存在"}
        if c["status"] == "published":
            return {"ok": True, "already": True}
        db.ex("UPDATE contents SET status='published', published_at=?, updated_at=? WHERE id=?", (db.now(), db.now(), cid))
        return {"ok": True}

    def skip_content(self, cid: int) -> dict:
        c = db.one("SELECT * FROM contents WHERE id=?", (cid,))
        if not c:
            return {"ok": False, "error": "内容不存在"}
        if c["status"] == "published":
            return {"ok": False, "error": "已发布内容不能跳过"}
        db.ex("UPDATE contents SET status='skipped', updated_at=? WHERE id=?", (db.now(), cid))
        return {"ok": True}

    def restore_content(self, cid: int) -> dict:
        c = db.one("SELECT * FROM contents WHERE id=?", (cid,))
        if not c or c["status"] != "skipped":
            return {"ok": False, "error": "只有已跳过内容可恢复"}
        db.ex("UPDATE contents SET status='ready', updated_at=? WHERE id=?", (db.now(), cid))
        return {"ok": True}

    def open_publish(self, platform: str) -> dict:
        meta = cfgmod.PLATFORMS.get(platform)
        if not meta:
            return {"ok": False, "error": "未知平台"}
        webbrowser.open(meta["publish_url"])
        return {"ok": True}

    def copy_text(self, text: str) -> dict:
        return {"ok": _set_clipboard(str(text))}

    def export_download(self, cid: int, what: str = "video") -> dict:
        c = db.one("SELECT * FROM contents WHERE id=?", (cid,))
        if not c:
            return {"ok": False, "error": "内容不存在"}
        dest_dir = paths.workspace() / "downloads" / c["day"] / f"c{cid:04d}"
        dest_dir.mkdir(parents=True, exist_ok=True)
        out: list[str] = []
        try:
            if what == "video" and c["video_path"]:
                src = paths.workspace() / c["video_path"]
                dst = dest_dir / "成片.mp4"
                if not dst.exists() or dst.stat().st_size != src.stat().st_size:
                    shutil.copy2(src, dst)
                out.append(str(dst))
            elif what in ("cover", "cards"):
                files = []
                if c["cover_path"]:
                    files.append(c["cover_path"])
                for rel in db.jloads(c["cards_json"] or "[]", []):
                    files.append(rel)
                seen = set()
                for rel in files:
                    if rel in seen:
                        continue
                    seen.add(rel)
                    src = paths.workspace() / rel
                    if src.exists():
                        dst = dest_dir / src.name
                        shutil.copy2(src, dst)
                        out.append(str(dst))
            if not out:
                return {"ok": False, "error": "该内容没有对应文件"}
            return {"ok": True, "paths": out, "dir": str(dest_dir), "folder": dest_dir.name}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def open_content_file(self, cid: int, what: str = "video") -> dict:
        c = db.one("SELECT * FROM contents WHERE id=?", (cid,))
        if not c:
            return {"ok": False, "error": "内容不存在"}
        if what == "pack":
            p = paths.workspace() / "outbox" / c["day"] / f"c{cid:04d}" / "发布包.md"
        elif what == "folder":
            p = paths.workspace() / "outbox" / c["day"] / f"c{cid:04d}"
        elif what == "video":
            p = paths.workspace() / (c["video_path"] or "")
        else:
            p = paths.workspace() / (c["cover_path"] or "")
        if not p.exists():
            return {"ok": False, "error": "文件不存在"}
        return {"ok": _open_path(p), "path": str(p)}

    # ---------------- 选题池 ----------------

    def topics_page(self) -> dict:
        day = db.today()
        items = topics.list_topics(day)
        sel = [t for t in items if t["status"] == "selected" and not t["used"]]
        used = [t for t in items if t["used"]]
        has_content = db.one("SELECT COUNT(*) n FROM contents WHERE day=?", (day,))["n"] > 0
        return {"day": day, "items": items, "selected": len(sel), "used": len(used), "has_content": has_content}

    def regenerate_topics(self) -> dict:
        day = db.today()
        if db.one("SELECT COUNT(*) n FROM contents WHERE day=?", (day,))["n"] > 0:
            return {"ok": False, "error": "今日已有内容产出，不能再重掷选题（避免与已渲染内容错位）"}
        topics.regenerate(day, cfgmod.load_config())
        return {"ok": True, **self.topics_page()}

    def adopt_topic(self, tid: int) -> dict:
        res = topics.adopt(tid)
        res.update({"page": self.topics_page()} if res.get("ok") else {})
        return res

    def drop_topic(self, tid: int) -> dict:
        res = topics.drop(tid)
        res.update({"page": self.topics_page()} if res.get("ok") else {})
        return res

    # ---------------- 素材库 ----------------

    def materials_page(self) -> dict:
        cfg = cfgmod.load_config()
        rows = materials.list_materials()
        base = media_server.media_base()
        for r in rows:
            r["thumb_url"] = f"{base}assets/thumbs/m{r['id']}.jpg" if r.get("thumb") else ""
            r.pop("thumb", None)
        counts = {
            "all": len(rows),
            "video": sum(1 for r in rows if r["kind"] == "video"),
            "image": sum(1 for r in rows if r["kind"] == "image"),
            "authorized": sum(1 for r in rows if r["authorized"]),
            "desensitized": sum(1 for r in rows if r["desensitized"]),
        }
        return {"items": rows, "counts": counts, "dirs": cfg.get("material_dirs", [])}

    def scan_materials(self) -> dict:
        res = materials.scan(cfgmod.load_config())
        return {"ok": True, **res, "page": self.materials_page()}

    def add_material_folder(self) -> dict:
        folder = _tk_dialog("dir", "选择素材文件夹（默认按「客户素材：未授权、未脱敏」入库）")
        if not folder:
            return {"ok": False, "canceled": True}
        res = materials.add_folder(folder, biz="其他", source="客户")
        return {"ok": res.get("ok", False), "error": res.get("error", ""), "added": res.get("added", 0), "page": self.materials_page()}

    def update_material(self, mid: int, field: str, value) -> dict:
        res = materials.update_material(mid, field, value)
        res.update({"page": self.materials_page()} if res.get("ok") else {})
        return res

    def open_material(self, mid: int) -> dict:
        m = db.one("SELECT * FROM materials WHERE id=?", (mid,))
        if not m:
            return {"ok": False, "error": "素材不存在"}
        return {"ok": _open_path(m["path"])}

    # ---------------- 数据 ----------------

    def metrics_page(self) -> dict:
        rep = db.kv_get("last_report", "")
        return {"summary": metrics.summary(), "rows": metrics.content_rows(30), "report": rep, "has_report": bool(rep)}

    def import_metrics(self) -> dict:
        p = _tk_dialog("file", "选择数据 CSV（列：content_id,day,platform,title,plays,likes,comments,saves,leads）", [("CSV 文件", "*.csv"), ("所有文件", "*.*")])
        if not p:
            return {"ok": False, "canceled": True}
        res = metrics.import_csv(p)
        if res.get("ok"):
            res["page"] = self.metrics_page()
            res["file"] = Path(p).name
        return res

    def download_template(self) -> dict:
        p = metrics.write_template()
        _open_path(Path(p).parent)
        return {"ok": True, "path": p}

    def collect_maitian(self) -> dict:
        res = metrics.collect_maitian(cfgmod.load_config())
        res["page"] = self.metrics_page()
        return res

    def generate_weekly(self) -> dict:
        w = metrics.weekly()
        db.kv_set("last_report", w["text"])
        return {"ok": True, "path": w["path"], "text": w["text"], "page": self.metrics_page()}

    def open_exports(self) -> dict:
        return {"ok": _open_path(paths.workspace() / "exports")}

    # ---------------- 设置 ----------------

    def _autostart_cmd(self) -> str:
        sp = paths
        if sp.is_frozen():
            return f'"{sp.app_root() / "创芯内容台.exe"}"'
        pyw = Path(sys.executable).with_name("pythonw.exe")
        exe = str(pyw if pyw.exists() else sys.executable)
        return f'"{exe}" "{sp.app_root() / "main.py"}"'

    def _get_autostart(self) -> bool:
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
                try:
                    winreg.QueryValueEx(k, "ChuangxinContentStudio")
                    return True
                except FileNotFoundError:
                    return False
        except Exception:
            return False

    def _set_autostart(self, enable: bool) -> None:
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE) as k:
                if enable:
                    winreg.SetValueEx(k, "ChuangxinContentStudio", 0, winreg.REG_SZ, self._autostart_cmd())
                else:
                    try:
                        winreg.DeleteValue(k, "ChuangxinContentStudio")
                    except FileNotFoundError:
                        pass
        except Exception:
            pass

    def settings_page(self) -> dict:
        cfg = cfgmod.load_config()
        sp = paths
        return {
            "config": self._public_config(cfg),
            "engines": engines.engine_status(cfg),
            "update": updater.state_for_ui(cfg),
            "system": {
                "version": __version__,
                "current_version": updater.current_version(),
                "app_root": str(sp.app_root()),
                "workspace": str(sp.workspace()),
                "frozen": sp.is_frozen(),
                "python": platform.python_version(),
                "os": platform.platform(),
                "autostart": self._get_autostart(),
            },
            "redlines": {
                "public_prices": cfgmod.PUBLIC_PRICES,
                "forbidden_count": len(cfgmod.FORBIDDEN_WORDS),
                "forbidden_sample": cfgmod.FORBIDDEN_WORDS[:8],
                "facts": cfgmod.FACTS,
            },
        }

    def save_settings(self, patch: dict) -> dict:
        patch = dict(patch or {})
        llm = patch.get("llm")
        cfg_old = cfgmod.load_config()
        if isinstance(llm, dict):
            key = llm.get("api_key")
            if key in ("********", None):
                llm.pop("api_key", None)
            if llm.get("enabled") and not (llm.get("api_key") or cfg_old.get("llm", {}).get("api_key")):
                return {"ok": False, "error": "启用大模型前需要填写 API Key"}
        vis = patch.get("visual")
        if isinstance(vis, dict):
            vkey = vis.get("api_key")
            if vkey in ("********", None):
                vis.pop("api_key", None)
            if vis.get("enabled"):
                merged = dict(cfg_old.get("visual", {}))
                merged.update(vis)
                if not (merged.get("base_url") and merged.get("model") and merged.get("api_key")):
                    return {"ok": False, "error": "启用 AI 配图前需要填写 Base URL、模型与 API Key"}
        # 只接受已知配置键
        allowed = {"llm", "visual", "schedule", "update", "desktop", "publish", "engines", "copy", "app_name", "company"}
        clean = {k: v for k, v in patch.items() if k in allowed}
        old = cfgmod.load_config()
        cfg = cfgmod.merge_and_save(clean)
        if "desktop" in clean:
            want = bool(clean["desktop"].get("autostart", old.get("desktop", {}).get("autostart", False)))
            if want != self._get_autostart():
                self._set_autostart(want)
        return {"ok": True, "page": self.settings_page()}

    # ---------------- 更新 ----------------

    def check_update(self, apply: bool = False) -> dict:
        cfg = cfgmod.load_config()
        res = updater.check_update(cfg, apply=bool(apply))
        if res.get("applied") and getattr(updater, "exit_requested", False):
            scheduler.EXIT_REQUESTED["value"] = True
        res["page"] = updater.state_for_ui(cfg)
        return res

    def open_inbox(self) -> dict:
        p = paths.workspace() / "updates" / "inbox"
        return {"ok": _open_path(p), "path": str(p)}

    def pick_update_zip(self) -> dict:
        p = _tk_dialog("file", "选择更新包（创芯内容台-vX.Y.Z-win64.zip）", [("更新包", "*.zip"), ("所有文件", "*.*")])
        if not p:
            return {"ok": False, "canceled": True}
        cfg = cfgmod.load_config()
        res = updater.stage_and_apply(p, cfg)
        res["page"] = updater.state_for_ui(cfg)
        return res

    def open_engine_folder(self, key: str = "") -> dict:
        cfg = cfgmod.load_config()
        if key == "workspace":
            p = paths.workspace()
        elif key == "app_root":
            p = paths.app_root()
        elif key == "exports":
            p = paths.workspace() / "exports"
        elif key == "logs":
            p = paths.workspace() / "logs"
        else:
            em = engines.engine_map(cfg)
            p = Path(em.get(key, {}).get("path", "") or paths.app_root())
        if not Path(p).exists():
            return {"ok": False, "error": "目录不存在"}
        return {"ok": _open_path(p), "path": str(p)}

    # ---------------- 其它 ----------------

    def quit_app(self) -> dict:
        scheduler.EXIT_REQUESTED["value"] = True
        if self._tray is not None:
            try:
                self._tray.stop()
            except Exception:
                pass
        if self._window is not None:
            try:
                self._window.destroy()
            except Exception:
                pass
        return {"ok": True}
