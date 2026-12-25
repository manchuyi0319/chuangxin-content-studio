"""数据回流与复盘：麦田只读采集（可选）、CSV 导入、汇总与周报。"""
from __future__ import annotations

import csv
from datetime import datetime, timedelta
from pathlib import Path

from . import config as cfgmod
from . import db, engines, packer, paths


def _int(v) -> int:
    try:
        return int(float(str(v).replace(",", "").strip() or 0))
    except Exception:
        return 0


def summary() -> dict:
    t = db.today()
    totals = db.one("SELECT COALESCE(SUM(plays),0) plays, COALESCE(SUM(likes),0) likes, COALESCE(SUM(comments),0) comments, COALESCE(SUM(saves),0) saves, COALESCE(SUM(leads),0) leads FROM metrics") or {}
    today = db.one("SELECT COALESCE(SUM(plays),0) plays, COALESCE(SUM(leads),0) leads FROM metrics WHERE day=?", (t,)) or {}
    ready = db.one("SELECT COUNT(*) n FROM contents WHERE day=? AND status='ready'", (t,))["n"]
    published_today = db.one("SELECT COUNT(*) n FROM contents WHERE day=? AND status='published'", (t,))["n"]
    pending_total = db.one("SELECT COUNT(*) n FROM contents WHERE status='ready'")["n"]
    published_total = db.one("SELECT COUNT(*) n FROM contents WHERE status='published'")["n"]
    has_metrics = (totals.get("plays") or 0) > 0 or (totals.get("leads") or 0) > 0
    week_start = (datetime.now() - timedelta(days=6)).strftime("%Y-%m-%d")
    week_pub = db.one("SELECT COUNT(*) n FROM contents WHERE day>=? AND status='published'", (week_start,))["n"]
    return {
        "today": t,
        "today_ready": ready,
        "today_published": published_today,
        "pending_total": pending_total,
        "published_total": published_total,
        "week_published": week_pub,
        "plays": totals.get("plays", 0),
        "likes": totals.get("likes", 0),
        "comments": totals.get("comments", 0),
        "saves": totals.get("saves", 0),
        "leads": totals.get("leads", 0),
        "today_plays": today.get("plays", 0),
        "today_leads": today.get("leads", 0),
        "has_data": has_metrics,
    }


def content_rows(limit: int = 30) -> list[dict]:
    return db.q(
        """
        SELECT c.id, c.day, c.slot, c.title, c.type, c.biz, c.status,
               COALESCE(SUM(m.plays),0) plays, COALESCE(SUM(m.likes),0) likes,
               COALESCE(SUM(m.comments),0) comments, COALESCE(SUM(m.saves),0) saves,
               COALESCE(SUM(m.leads),0) leads,
               COUNT(m.id) metric_rows
        FROM contents c LEFT JOIN metrics m ON m.content_id = c.id
        GROUP BY c.id ORDER BY c.day DESC, c.slot ASC LIMIT ?
        """,
        (limit,),
    )


def import_csv(path: str) -> dict:
    p = Path(path)
    if not p.exists():
        return {"ok": False, "error": "文件不存在"}
    n = 0
    skipped = 0
    today = db.today()
    with p.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            row = {(k or "").strip(): (v or "").strip() for k, v in row.items()}
            day = row.get("day") or today
            platform = row.get("platform") or ""
            cid = _int(row.get("content_id") or 0)
            title = row.get("title") or ""
            if not (row.get("plays") or row.get("leads") or row.get("likes")):
                skipped += 1
                continue
            db.ex(
                """INSERT INTO metrics(content_id, day, platform, title, plays, likes, comments, saves, leads, collected_at)
                   VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (cid, day, platform, title, _int(row.get("plays")), _int(row.get("likes")),
                 _int(row.get("comments")), _int(row.get("saves")), _int(row.get("leads")), db.now()),
            )
            n += 1
    return {"ok": True, "imported": n, "skipped": skipped}


def write_template() -> str:
    out_dir = paths.workspace() / "exports"
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / "数据导入模板.csv"
    today = db.today()
    rows = db.q("SELECT id, title FROM contents WHERE day=? ORDER BY slot", (today,))
    with p.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["content_id", "day", "platform", "title", "plays", "likes", "comments", "saves", "leads"])
        if rows:
            for r in rows:
                for pf in ("douyin", "shipinhao", "xiaohongshu"):
                    w.writerow([r["id"], today, pf, r["title"], 0, 0, 0, 0, 0])
        else:
            w.writerow(["", today, "douyin", "示例标题", 0, 0, 0, 0, 0])
    return str(p)


def collect_maitian(cfg: dict) -> dict:
    res = engines.maitian_run_metrics(cfg)
    if res.get("ok"):
        res["note"] = "麦田已执行 metrics（只读采集）。采集结果可在麦田报告中查看；如需进入本应用数据看板，请导出 CSV 后导入。"
    return res


def weekly() -> dict:
    today = datetime.now()
    start = (today - timedelta(days=6)).strftime("%Y-%m-%d")
    end = today.strftime("%Y-%m-%d")
    produced = db.one("SELECT COUNT(*) n FROM contents WHERE day>=? AND day<=? AND status IN ('ready','published')", (start, end))["n"]
    published = db.one("SELECT COUNT(*) n FROM contents WHERE day>=? AND day<=? AND status='published'", (start, end))["n"]
    totals = db.one(
        "SELECT COALESCE(SUM(plays),0) plays, COALESCE(SUM(likes),0) likes, COALESCE(SUM(comments),0) comments, COALESCE(SUM(saves),0) saves, COALESCE(SUM(leads),0) leads FROM metrics WHERE day>=? AND day<=?",
        (start, end),
    ) or {}
    rows = db.q(
        """SELECT m.day, c.title, m.platform, m.plays, m.likes, m.comments, m.leads
           FROM metrics m LEFT JOIN contents c ON c.id=m.content_id
           WHERE m.day>=? AND m.day<=? ORDER BY m.day DESC, m.plays DESC LIMIT 40""",
        (start, end),
    )
    pf_names = {k: v["short"] for k, v in cfgmod.PLATFORMS.items()}
    for r in rows:
        r["platform"] = pf_names.get(r.get("platform", ""), r.get("platform") or "-")
        r["title"] = r.get("title") or "未关联内容"
    data = {
        "produced": produced,
        "published": published,
        "plays": totals.get("plays", 0),
        "likes": totals.get("likes", 0),
        "comments": totals.get("comments", 0),
        "saves": totals.get("saves", 0),
        "leads": totals.get("leads", 0),
        "rows": rows,
    }
    p = packer.write_weekly(end, data)
    return {"path": str(p), "text": p.read_text(encoding="utf-8"), "data": data}
