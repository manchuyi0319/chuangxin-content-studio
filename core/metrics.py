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
    due = backfill_due()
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
        "backfill_count": len(due),
        "backfill_due": due[:5],
        "sources": sources(),
    }


def biz_performance(days: int = 30) -> list[dict]:
    """按业务线汇总内容表现（仅统计能匹配到本地内容的回流数据）。"""
    start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    rows = db.q(
        """SELECT c.biz biz, COUNT(DISTINCT c.id) n, COALESCE(SUM(m.plays),0) plays, COALESCE(SUM(m.likes),0) likes,
                  COALESCE(SUM(m.comments),0) comments, COALESCE(SUM(m.leads),0) leads
           FROM contents c JOIN metrics m ON m.content_id=c.id
           WHERE c.day>=? AND c.biz<>'' GROUP BY c.biz ORDER BY plays DESC, n DESC""",
        (start,),
    )
    for r in rows:
        n = max(1, int(r["n"] or 0))
        r["avg_plays"] = round(int(r["plays"] or 0) / n)
        r["avg_likes"] = round(int(r["likes"] or 0) / n, 1)
        r["avg_leads"] = round(int(r["leads"] or 0) / n, 1)
    return rows


def insights(days: int = 30) -> dict:
    """数据闭环洞察：哪条业务线值得多做、哪条该压缩（供看板与题目加权共用）。"""
    rows = biz_performance(days)
    total_n = sum(int(r.get("n") or 0) for r in rows)
    total_plays = sum(int(r.get("plays") or 0) for r in rows)
    out: dict = {"rows": rows, "total_plays": total_plays, "total_contents": total_n, "best": None, "worst": None, "advice": [], "has_data": total_plays > 0}
    if not rows or total_plays <= 0 or total_n < 1:
        return out
    overall = total_plays / total_n
    out["overall_avg"] = round(overall)
    out["best"] = rows[0]
    out["worst"] = rows[-1]
    best, worst = out["best"], out["worst"]
    out["advice"].append(f"优先「{best['biz']}」：近 {days} 天均播 {best['avg_plays']}，整体均播约 {round(overall)}")
    if worst and worst["biz"] != best["biz"] and float(worst.get("avg_plays") or 0) < overall * 0.6:
        out["advice"].append(f"压缩「{worst['biz']}」：均播 {worst['avg_plays']}，低于整体 40% 以上；选题评分会自动降权")
    return out


def sources() -> dict:
    """指标数据来源分布：CSV / 麦田账号作品 / 麦田已发作品。"""
    rows = db.q("SELECT COALESCE(source,'csv') src, COUNT(*) n, MAX(collected_at) last FROM metrics GROUP BY COALESCE(source,'csv')")
    out = {"csv": 0, "maitian_account": 0, "maitian_episode": 0, "last_maitian": "", "last_csv": "", "total": 0}
    for r in rows:
        k = r["src"] if r["src"] in out else "csv"
        out[k] = out.get(k, 0) + int(r["n"] or 0)
        out["total"] += int(r["n"] or 0)
        if str(r["src"]).startswith("maitian") and (r["last"] or "") > out["last_maitian"]:
            out["last_maitian"] = r["last"] or ""
        if r["src"] == "csv" and (r["last"] or "") > out["last_csv"]:
            out["last_csv"] = r["last"] or ""
    return out


def backfill_due(hours: int = 24, limit: int = 20) -> list[dict]:
    """发布超过 N 小时但还没有任何回流数据的内容（提醒去采集/导入）。"""
    cutoff = (datetime.now() - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
    rows = db.q(
        """SELECT c.id, c.day, c.title, c.published_at FROM contents c
           WHERE c.status='published' AND c.published_at<>'' AND c.published_at<=?
             AND NOT EXISTS (SELECT 1 FROM metrics m WHERE m.content_id=c.id AND m.content_id>0)
           ORDER BY c.published_at ASC LIMIT ?""",
        (cutoff, limit),
    )
    now = datetime.now()
    for r in rows:
        try:
            dt = datetime.strptime(str(r["published_at"])[:19], "%Y-%m-%d %H:%M:%S")
            r["hours"] = int((now - dt).total_seconds() // 3600)
        except Exception:
            r["hours"] = 0
    return rows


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
    """把麦田已采集的数据导入本应用看板（只读，不联网）。"""
    from . import maitian

    res = maitian.import_metrics(cfg)
    if res.get("ok"):
        res["note"] = (
            f"已从麦田同步 {res.get('total', 0)} 行（账号作品 {res.get('account_rows', 0)} / 已发作品 {res.get('episode_rows', 0)}），"
            f"其中 {res.get('matched', 0)} 条匹配到本应用内容"
        )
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
    pf_names.update({"bilibili": "B站", "xhs": "小红书", "channels": "视频号"})
    for r in rows:
        r["platform"] = pf_names.get(r.get("platform", ""), r.get("platform") or "-")
        r["title"] = r.get("title") or "未关联内容"
    ins = insights(7)
    data = {
        "produced": produced,
        "published": published,
        "plays": totals.get("plays", 0),
        "likes": totals.get("likes", 0),
        "comments": totals.get("comments", 0),
        "saves": totals.get("saves", 0),
        "leads": totals.get("leads", 0),
        "rows": rows,
        "biz_rows": biz_performance(7),
        "advice": ins.get("advice", []),
    }
    p = packer.write_weekly(end, data)
    return {"path": str(p), "text": p.read_text(encoding="utf-8"), "data": data}
