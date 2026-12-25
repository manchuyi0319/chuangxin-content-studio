"""给桌面界面（pywebview JS 桥 / 开发态 HTTP 桥）暴露的全部 API 方法。"""
from __future__ import annotations

import ctypes
import hashlib
import os
import platform
import re
import shutil
import sys
import webbrowser
from datetime import datetime, timedelta
from pathlib import Path

from . import APP_NAME, __version__
from . import audio, visual
from . import aiguard
from . import config as cfgmod
from . import db, engines, maitian, materials, media_server, metrics, packer, paths, pipeline, qc, scheduler, scripts, topics, updater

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
        # 首次启动自动就绪：麦田配置（只读采集）+ 内嵌发布助手；再扫描一次素材（幂等，增量）
        try:
            cfg = cfgmod.load_config()
            maitian.ensure_setup(cfg)
            materials.scan(cfg)
        except Exception:
            pass

    # ---------------- 公共拼装 ----------------

    def _public_config(self, cfg: dict) -> dict:
        out = dict(cfg)
        llm = dict(cfg.get("llm", {}))
        llm["has_key"] = bool(llm.get("api_key"))
        llm["api_key"] = "********" if llm.get("api_key") else ""
        out["llm"] = llm
        vis = cfg.get("visual", {}) or {}
        im = dict(vis.get("image", {}) or {})
        vd = dict(vis.get("video", {}) or {})
        im["has_key"] = bool(im.get("api_key"))
        im["api_key"] = "********" if im.get("api_key") else ""
        vd["has_key"] = bool(vd.get("api_key"))
        vd["api_key"] = "********" if vd.get("api_key") else ""
        vd["has_access_key"] = bool(vd.get("access_key"))
        vd["access_key"] = "********" if vd.get("access_key") else ""
        vd["has_secret_key"] = bool(vd.get("secret_key"))
        vd["secret_key"] = "********" if vd.get("secret_key") else ""
        out["visual"] = {"material_policy": vis.get("material_policy") or "auto", "image": im, "video": vd}
        tts = dict(cfg.get("tts", {}) or {})
        tts["has_key"] = bool(tts.get("api_key"))
        tts["api_key"] = "********" if tts.get("api_key") else ""
        out["tts"] = tts
        return out

    def _api_status(self, cfg: dict) -> dict:
        vis = cfg.get("visual", {}) or {}
        im = vis.get("image", {}) or {}
        vd = vis.get("video", {}) or {}
        tts = cfg.get("tts", {}) or {}
        llm = cfg.get("llm", {}) or {}
        return {
            "llm": {"enabled": bool(llm.get("enabled") and llm.get("api_key")), "model": llm.get("model", "")},
            "image": {"enabled": visual.image_enabled(cfg), "provider": im.get("provider", ""), "model": im.get("model", "")},
            "video": {"enabled": visual.video_enabled(cfg), "provider": vd.get("provider", ""), "model": vd.get("model", "")},
            "tts": {"enabled": audio.tts_enabled(cfg), "model": tts.get("model", ""), "voice": tts.get("voice", "")},
            "policy": vis.get("material_policy") or "auto",
            "guard": {"enabled": bool(aiguard.guard_cfg(cfg).get("enabled", True)), "confirm_before_run": bool(aiguard.guard_cfg(cfg).get("confirm_before_run", False)),
                      "used": aiguard.used_today(cfg)},
        }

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
        summ = metrics.summary()
        try:
            mt = maitian.status(cfg)
        except Exception:  # noqa: BLE001
            mt = {"ready": False, "initialized": False, "last_collect": "", "import": {}}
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
            "summary": summ,
            "engines": list(emap.values()),
            "engine_modes": {k: {"ready": v["ready"], "mode": v["mode"], "note": v["note"]} for k, v in emap.items()},
            "update": updater.state_for_ui(cfg),
            "pipeline": pipeline.snapshot(),
            "config_public": self._public_config(cfg),
            "data_source": {
                "maitian_ready": bool(mt.get("ready")),
                "maitian_initialized": bool(mt.get("initialized")),
                "maitian_last_collect": mt.get("last_collect", ""),
                "maitian_import": mt.get("import", {}),
                "backfill": summ.get("backfill_count", 0),
                "sources": summ.get("sources", {}),
            },
            "api_status": self._api_status(cfg),
            "maitian_job": maitian.job_state(),
            "ai_usage": aiguard.summary(cfg),
        }

    def today(self) -> dict:
        day = db.today()
        return {"day": day, "contents": self._today_contents(day), "summary": metrics.summary(), "ai_usage": aiguard.summary(cfgmod.load_config())}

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

    def run_pipeline(self, force: bool = True, allow_ai: bool = True) -> dict:
        day = db.today()
        if pipeline.snapshot().get("running"):
            return {"ok": False, "error": "流水线正在运行中"}
        if not force:
            n = db.one("SELECT COUNT(*) n FROM contents WHERE day=?", (day,))["n"]
            if n:
                return {"ok": True, "skipped": True, "message": "今日已有内容"}
        res = pipeline.start(day=day, force=bool(force), trigger="manual", allow_ai=bool(allow_ai))
        if res.get("ok"):
            db.kv_set("auto_day", day) if not force else None
        return res

    def pipeline_status(self) -> dict:
        return {"pipeline": pipeline.snapshot(), "summary": metrics.summary(), "maitian_job": maitian.job_state()}

    def pipeline_logs(self) -> dict:
        runs = db.q("SELECT id, day, kind, status, detail, started_at, finished_at FROM runs ORDER BY id DESC LIMIT 20")
        for r in runs:
            detail = r.get("detail") or ""
            r["summary"] = detail if not detail.startswith("{") else db.jloads(detail, {})
            try:
                if r.get("started_at") and r.get("finished_at"):
                    a = datetime.strptime(r["started_at"][:19], "%Y-%m-%d %H:%M:%S")
                    b = datetime.strptime(r["finished_at"][:19], "%Y-%m-%d %H:%M:%S")
                    r["seconds"] = int((b - a).total_seconds())
                else:
                    r["seconds"] = None
            except Exception:
                r["seconds"] = None
        return {"runs": runs, "current": pipeline.snapshot()}

    def retry_content(self, cid: int) -> dict:
        res = pipeline.retry_one(int(cid))
        if res.get("ok"):
            res["content"] = next((c for c in self._today_contents(db.today()) if c["id"] == int(cid)), None)
        return res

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

    def content_detail(self, cid: int) -> dict:
        c = db.one("SELECT * FROM contents WHERE id=?", (cid,))
        if not c:
            return {"ok": False, "error": "内容不存在"}
        ui = self._content_ui(c)
        mats = []
        for mid in db.jloads(c.get("material_ids") or "[]", []):
            m = db.one("SELECT id, path, title, kind, duration, source, biz, authorized, desensitized FROM materials WHERE id=?", (mid,))
            if m:
                mats.append(m)
        timeline = []
        for line in str(c.get("script") or "").splitlines():
            mm = re.match(r"^\s*(\d+[–\-—]\d+s)\s*(钩子|要点[①②③]|收尾)[：:]\s*(.+)$", line.strip())
            if mm:
                timeline.append({"range": mm.group(1), "label": mm.group(2), "text": mm.group(3).strip()})
        td = paths.workspace() / "outbox" / c["day"] / f"c{c['id']:04d}"
        files = []
        for label, fp in [
            ("成片", paths.workspace() / (c.get("video_path") or "_none_")),
            ("封面", paths.workspace() / (c.get("cover_path") or "_none_")),
            ("字幕 SRT", td / "subtitles.srt"),
            ("发布包", td / "发布包.md"),
            ("文案 JSON", td / "copy.json"),
            ("逐项清单", td / "checklist.md"),
        ]:
            if fp.exists():
                files.append({"label": label, "name": fp.name, "kb": int(fp.stat().st_size / 1024) or 1})
        for rel in db.jloads(c.get("cards_json") or "[]", []):
            fp = paths.workspace() / rel
            if fp.exists():
                files.append({"label": "图文卡", "name": fp.name, "kb": int(fp.stat().st_size / 1024)})
        return {"ok": True, "content": ui, "materials": mats, "timeline": timeline, "files": files}

    def export_day(self, day: str = "") -> dict:
        day = day or db.today()
        rows = db.q("SELECT * FROM contents WHERE day=? AND status IN ('ready','published') ORDER BY slot", (day,))
        if not rows:
            return {"ok": False, "error": "这一天还没有可导出的成品"}
        outdir = paths.workspace() / "exports" / f"发布_{day}"
        outdir.mkdir(parents=True, exist_ok=True)
        n = 0
        for c in rows:
            safe = re.sub(r"[\\/:*?\"<>|\s]+", "_", (c.get("title") or f"c{c['id']}"))[:24]
            sub = outdir / f"c{c['id']:04d}_{safe}"
            sub.mkdir(parents=True, exist_ok=True)
            src_dir = paths.workspace() / "outbox" / c["day"] / f"c{c['id']:04d}"
            for name in ("发布包.md", "copy.json", "checklist.md", "subtitles.srt"):
                sp = src_dir / name
                if sp.exists():
                    shutil.copy2(sp, sub / ("字幕.srt" if name == "subtitles.srt" else name))
            if c.get("video_path"):
                vp = paths.workspace() / c["video_path"]
                if vp.exists():
                    shutil.copy2(vp, sub / "成片.mp4")
            if c.get("cover_path"):
                cp = paths.workspace() / c["cover_path"]
                if cp.exists():
                    shutil.copy2(cp, sub / "封面.jpg")
            for i, rel in enumerate(db.jloads(c.get("cards_json") or "[]", []), 1):
                fp = paths.workspace() / rel
                if fp.exists():
                    shutil.copy2(fp, sub / f"图文卡_{i}.png")
            n += 1
        return {"ok": True, "count": n, "path": str(outdir), "name": outdir.name, "opened": _open_path(outdir)}

    def open_publish(self, platform: str) -> dict:
        meta = cfgmod.PLATFORMS.get(platform)
        if not meta:
            return {"ok": False, "error": "未知平台"}
        webbrowser.open(meta["publish_url"])
        return {"ok": True}

    def copy_text(self, text: str) -> dict:
        return {"ok": _set_clipboard(str(text))}

    def copy_all(self, cid: int, platform: str = "") -> dict:
        """整套复制：把某平台（或全部平台）的标题+正文+话题+首评拼成一段放进剪贴板，发布页一次粘贴。"""
        c = db.one("SELECT * FROM contents WHERE id=?", (int(cid),))
        if not c:
            return {"ok": False, "error": "内容不存在"}
        copy = db.jloads(c.get("copy_json") or "{}", {})
        pfs = [platform] if platform else [p for p in ("douyin", "shipinhao", "xiaohongshu") if p in copy]
        blocks = []
        for pf in pfs:
            cp = copy.get(pf) or {}
            if not cp:
                continue
            meta = cfgmod.PLATFORMS.get(pf, {"name": pf})
            blocks.append(
                "\n".join(
                    [
                        f"【{meta['name']}】" if len(pfs) > 1 else "",
                        f"标题：{cp.get('title', '')}",
                        "",
                        str(cp.get("body") or ""),
                        "",
                        f"话题：{cp.get('hashtags', '')}",
                        f"首评：{cp.get('first_comment', '')}",
                    ]
                ).strip()
            )
        if not blocks:
            return {"ok": False, "error": "没有可复制的文案"}
        text = "\n\n".join(blocks)
        return {"ok": _set_clipboard(text), "chars": len(text), "platforms": pfs}

    def publish_plan(self, day: str = "", save: bool = True) -> dict:
        """发布排期清单：按内容给出建议发布时间（可改），可导出 Markdown。"""
        day = day or db.today()
        rows = db.q("SELECT * FROM contents WHERE day=? AND status IN ('ready','published') ORDER BY slot", (day,))
        default_times = ["09:00", "12:30", "18:30", "21:00"]
        items = []
        for i, c in enumerate(rows):
            copy = db.jloads(c.get("copy_json") or "{}", {})
            plan_time = (c.get("plan_time") or "").strip() or default_times[min(i, len(default_times) - 1)]
            items.append(
                {
                    "id": c["id"],
                    "slot": c["slot"],
                    "title": c["title"],
                    "type": c["type"],
                    "type_name": TYPE_NAMES.get(c["type"], "内容"),
                    "biz": c.get("biz") or "",
                    "status": c["status"],
                    "plan_time": plan_time,
                    "duration": c.get("duration") or 0,
                    "platforms": [k for k in ("douyin", "shipinhao", "xiaohongshu") if k in copy],
                    "published_at": c.get("published_at") or "",
                }
            )
        path = ""
        if save and rows:
            out = paths.workspace() / "exports"
            out.mkdir(parents=True, exist_ok=True)
            p = out / f"发布排期_{day}.md"
            pf_names = {"douyin": "抖音", "shipinhao": "视频号", "xiaohongshu": "小红书"}
            lines = [f"# 发布排期清单 · {day}", "", "| 时间 | 编号 | 标题 | 形态 | 业务线 | 平台 | 状态 |", "|---|---|---|---|---|---|---|"]
            for it in items:
                pfn = "、".join(pf_names.get(k, k) for k in it["platforms"])
                lines.append(
                    f"| {it['plan_time']} | c{it['id']:04d} | {it['title'][:22]} | {it['type_name']} | {it['biz']} | {pfn} | {'已发布' if it['status'] == 'published' else '待发布'} |"
                )
            lines += [
                "",
                "## 每条发布步骤",
                "1. 打开对应平台发布页，上传成片 / 图文卡（成片在 `outbox/<日期>/cXXXX/`，或点「导出今日全部」）",
                "2. 今日发布页点「整套复制」粘贴标题、正文、话题；首评发布后补在评论区",
                "3. 在平台发布页勾选 AI 生成 / AI 辅助创作声明",
                "4. 回到「创芯内容台 → 今日发布」勾选 3 项并点「已发布 ✓」",
                "",
            ]
            p.write_text("\n".join(lines), encoding="utf-8")
            path = str(p)
        return {"ok": True, "day": day, "items": items, "path": path}

    def set_plan_time(self, cid: int, plan_time: str = "") -> dict:
        t = str(plan_time or "").strip()
        if t and not re.match(r"^([01]\d|2[0-3]):[0-5]\d$", t):
            return {"ok": False, "error": "时间格式应为 HH:MM"}
        db.ex("UPDATE contents SET plan_time=?, updated_at=? WHERE id=?", (t, db.now(), int(cid)))
        return {"ok": True, "page": self.publish_plan("", save=True)}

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

    def _enrich_topics(self, items: list[dict], day: str) -> list[dict]:
        cfg = cfgmod.load_config()
        sel = [t for t in items if t["status"] == "selected" and not t["used"]]
        order = {t["id"]: i for i, t in enumerate(sel)}
        clip_srcs = materials.find_clip_sources(cfg)
        v_on = visual.video_enabled(cfg)
        im_on = visual.image_enabled(cfg)
        policy = (cfg.get("visual") or {}).get("material_policy") or "auto"
        prefer_ai = policy == "ai" and (v_on or im_on)
        for t in items:
            ctype, note = None, ""
            if t.get("content_id"):
                c = db.one("SELECT type, source_note FROM contents WHERE id=?", (t["content_id"],))
                if c:
                    ctype = c["type"]
                    note = c.get("source_note") or ""
            if not ctype:
                if t["status"] == "selected":
                    ctype = ["clip", "theme", "card"][order.get(t["id"], 0) % 3]
                    if ctype == "clip" and prefer_ai:
                        ctype = "theme"
                else:
                    ctype = "clip" if (t["status"] == "candidate" and clip_srcs and not prefer_ai) else "theme"
            if not note:
                if ctype == "clip" and clip_srcs:
                    mat, mnote = materials.pick_clip_source(
                        clip_srcs, {"title": t["title"], "biz": t.get("biz", ""), "script": t.get("angle") or ""}, day, t["id"]
                    )
                    if mat:
                        prefix = mnote + "：" if mnote else "轮换匹配素材："
                        note = f"{prefix}《{Path(mat['path']).name}》（{int(float(mat['duration']))}s） · 顶部品牌条，不遮挡原片"
                elif ctype == "theme":
                    if policy == "local":
                        note = "品牌模板成片（配乐） · 仅本地素材，不调用 AI 生成"
                    elif policy == "ai" and v_on:
                        note = "AI 视频开场 + 品牌要点页（配乐 · 附 SRT 字幕）"
                    elif v_on:
                        note = "品牌模板成片（配乐 · 附 SRT 字幕） · 可接 AI 视频开场"
                    elif im_on:
                        note = "品牌模板成片（配乐 · 附 SRT 字幕） · 封面与要点页可用 AI 配图"
                    else:
                        note = "品牌模板成片（配乐 · 附 SRT 字幕）"
                elif ctype == "card":
                    note = "小红书 3 张图文卡" + (" · 仅本地模板" if policy == "local" else (" · 封面可用 AI 配图" if im_on else ""))
                elif ctype == "clip":
                    note = "素材库暂无可用切片源，将自动降级为模板成片"
            t["preview"] = {"type": ctype, "type_name": TYPE_NAMES.get(ctype, "内容"), "note": note}
        return items

    def topics_page(self) -> dict:
        day = db.today()
        items = self._enrich_topics(topics.list_topics(day), day)
        sel = [t for t in items if t["status"] == "selected" and not t["used"]]
        used = [t for t in items if t["used"]]
        has_content = db.one("SELECT COUNT(*) n FROM contents WHERE day=?", (day,))["n"] > 0
        return {"day": day, "items": items, "selected": len(sel), "used": len(used), "has_content": has_content, "weights": topics.biz_weights()}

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
        cfg = cfgmod.load_config()
        try:
            mt = maitian.status(cfg)
        except Exception:  # noqa: BLE001
            mt = {}
        return {"summary": metrics.summary(), "rows": metrics.content_rows(30), "report": rep, "has_report": bool(rep),
                "insights": metrics.insights(30),
                "sources": metrics.sources(), "maitian": {"ready": mt.get("ready"), "initialized": mt.get("initialized"), "last_collect": mt.get("last_collect", ""), "import": mt.get("import", {})}}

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

    # ---------------- 账号与数据源（麦田只读采集） ----------------

    def data_sources_page(self) -> dict:
        cfg = cfgmod.load_config()
        st = maitian.status(cfg)
        summ = metrics.summary()
        return {
            "maitian": st,
            "job": maitian.job_state(),
            "sources": metrics.sources(),
            "import": st.get("import") or {},
            "api": self._api_status(cfg),
            "schedule": {"metrics_time": cfg.get("schedule", {}).get("metrics_time", "07:00"), "metrics_auto": cfg.get("schedule", {}).get("metrics_auto", True)},
            "backfill": summ.get("backfill_due", []),
            "backfill_count": summ.get("backfill_count", 0),
            "maitian_last_collect": db.kv_get("maitian_last_collect", ""),
        }

    def maitian_init(self, force: bool = False) -> dict:
        res = maitian.init_config(cfgmod.load_config(), force=bool(force))
        res["page"] = self.data_sources_page()
        return res

    def maitian_login(self, only: str = "") -> dict:
        res = maitian.login(cfgmod.load_config(), str(only or ""))
        res["page"] = self.data_sources_page()
        return res

    def maitian_doctor(self, only: str = "") -> dict:
        res = maitian.doctor(cfgmod.load_config(), str(only or ""))
        res["page"] = self.data_sources_page()
        return res

    def maitian_collect(self) -> dict:
        res = maitian.collect_async(cfgmod.load_config(), trigger="manual")
        res["job"] = maitian.job_state()
        return res

    def maitian_import(self) -> dict:
        res = metrics.collect_maitian(cfgmod.load_config())
        res["page"] = self.data_sources_page()
        res["metrics"] = self.metrics_page()
        return res

    def maitian_open_dir(self, key: str = "dir") -> dict:
        cfg = cfgmod.load_config()
        if key == "profile":
            p = paths.workspace() / "maitian" / "chrome-profile"
            p.mkdir(parents=True, exist_ok=True)
        else:
            p = maitian.dir_of(cfg)
        if not Path(p).exists():
            return {"ok": False, "error": "目录不存在"}
        return {"ok": _open_path(p), "path": str(p)}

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
            "ai_usage": aiguard.summary(cfg),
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
            old_vis = cfg_old.get("visual", {}) or {}
            im = vis.get("image")
            if isinstance(im, dict):
                if im.get("api_key") in ("********", None):
                    im.pop("api_key", None)
                merged = dict(old_vis.get("image", {}) or {})
                merged.update(im)
                if not isinstance(merged.get("enabled"), bool):
                    merged["enabled"] = bool(merged.get("enabled"))
                if merged.get("enabled") and not (merged.get("base_url") and merged.get("model") and merged.get("api_key")):
                    return {"ok": False, "error": "启用 AI 配图前需要填写 Base URL、模型与 API Key"}
            vd = vis.get("video")
            if isinstance(vd, dict):
                for k in ("api_key", "access_key", "secret_key"):
                    if vd.get(k) in ("********", None):
                        vd.pop(k, None)
                merged = dict(old_vis.get("video", {}) or {})
                merged.update(vd)
                if merged.get("enabled"):
                    prov = merged.get("provider") or "custom"
                    if not merged.get("base_url"):
                        return {"ok": False, "error": "启用 AI 视频前需要填写 Base URL"}
                    if prov == "custom":
                        if not (merged.get("endpoint") and merged.get("poll_endpoint")):
                            return {"ok": False, "error": "自定义视频接口需要填写「提交地址」和「查询地址模板」"}
                        if not merged.get("request_template"):
                            return {"ok": False, "error": "自定义视频接口需要填写「请求 JSON 模板」"}
                    else:
                        if not merged.get("model"):
                            return {"ok": False, "error": "启用 AI 视频前需要填写模型名"}
                        if prov == "kling":
                            if not ((merged.get("access_key") and merged.get("secret_key")) or merged.get("api_key")):
                                return {"ok": False, "error": "可灵需要填写 Access Key + Secret Key（或 API Key）"}
                        elif not merged.get("api_key"):
                            return {"ok": False, "error": "启用 AI 视频前需要填写 API Key"}
            pol = vis.get("material_policy")
            if pol is not None:
                if pol not in ("auto", "local", "ai"):
                    return {"ok": False, "error": "素材策略只能是 auto / local / ai"}
                if pol == "ai":
                    im2 = dict(old_vis.get("image", {}) or {})
                    im2.update(vis.get("image") or {})
                    vd2 = dict(old_vis.get("video", {}) or {})
                    vd2.update(vis.get("video") or {})
                    if not (bool(im2.get("enabled")) or bool(vd2.get("enabled"))):
                        return {"ok": False, "error": "素材策略选「优先 AI 生成」前，请先启用 AI 配图或 AI 视频"}
            patch["visual"] = {k: v for k, v in vis.items() if k in ("image", "video", "material_policy")}
        tts = patch.get("tts")
        if isinstance(tts, dict):
            if tts.get("api_key") in ("********", None):
                tts.pop("api_key", None)
            merged = dict(cfg_old.get("tts", {}) or {})
            merged.update(tts)
            if merged.get("enabled") and not (merged.get("base_url") and merged.get("api_key")):
                return {"ok": False, "error": "启用旁白配音前需要填写 Base URL 与 API Key"}
        ag = patch.get("ai_guard")
        if isinstance(ag, dict):
            clean_ag: dict = {
                "enabled": bool(ag.get("enabled", True)),
                "confirm_before_run": bool(ag.get("confirm_before_run", False)),
            }
            for k in ("daily_llm", "daily_image", "daily_video", "daily_tts"):
                try:
                    clean_ag[k] = max(0, min(1000, int(ag.get(k, 0))))
                except Exception:
                    clean_ag[k] = 0
            patch["ai_guard"] = clean_ag
        # 只接受已知配置键
        allowed = {"llm", "visual", "tts", "ai_guard", "schedule", "update", "desktop", "publish", "engines", "copy", "app_name", "company"}
        clean = {k: v for k, v in patch.items() if k in allowed}
        old = cfgmod.load_config()
        cfg = cfgmod.merge_and_save(clean)
        if "desktop" in clean:
            want = bool(clean["desktop"].get("autostart", old.get("desktop", {}).get("autostart", False)))
            if want != self._get_autostart():
                self._set_autostart(want)
        return {"ok": True, "page": self.settings_page()}

    def reset_ai_usage(self) -> dict:
        """清空今日 AI 调用台账（仅重置计数，方便测试或误操作后恢复）。"""
        aiguard.reset_today()
        return {"ok": True, "page": self.settings_page()}

    # ---------------- 更新 ----------------

    def check_update(self, apply: bool = False) -> dict:
        cfg = cfgmod.load_config()
        res = updater.check_update(cfg, apply=bool(apply), force_online=True)
        if res.get("applied") and getattr(updater, "exit_requested", False):
            scheduler.EXIT_REQUESTED["value"] = True
        res["page"] = updater.state_for_ui(cfg)
        return res

    def create_shortcut(self) -> dict:
        """在桌面与开始菜单创建快捷方式（打包版指向当前 exe；开发态指向 dist 打包版）。"""
        from . import shortcut

        res = shortcut.create_shortcuts(force=True)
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
