"""选题池：每日生成候选、打分、去重、选出当日 N 条。"""
from __future__ import annotations

import hashlib
from datetime import datetime

from . import config, db, llm


def _jitter(day: str, title: str) -> float:
    h = hashlib.md5(f"{day}|{title}".encode("utf-8")).hexdigest()
    return (int(h[:4], 16) / 0xFFFF - 0.5) * 0.5  # -0.25 ~ +0.25


def _recent_titles(days: int = 14) -> set[str]:
    rows = db.q("SELECT title FROM topics WHERE day >= date('now','localtime',?) AND day < date('now','localtime')", (f"-{days} day",))
    return {r["title"] for r in rows}


def _llm_extra(cfg: dict) -> list[dict]:
    if not (cfg.get("llm", {}).get("enabled") and cfg.get("llm", {}).get("api_key")):
        return []
    prompt = (
        "请为湖南创芯（AIGC 人才与内容基地）产出 5 个短视频选题，业务线限于：招生AIGC、招商可视化、智能体、基地日常、品牌。"
        "要求：只讲方法、流程、幕后、作品解析，不承诺就业或收益，不出现任何价格数字。"
        '只返回 JSON 数组，元素为 {"title":"...","angle":"...","biz":"..."}，标题不超过 24 字。'
    )
    data = llm.chat_json(cfg, "你是内容策划，输出严格 JSON。", prompt)
    out = []
    if isinstance(data, list):
        for it in data:
            if isinstance(it, dict) and it.get("title"):
                out.append(
                    {
                        "title": str(it["title"])[:30],
                        "angle": str(it.get("angle", "AI 推荐"))[:12],
                        "biz": str(it.get("biz", "品牌"))[:10],
                        "score": 7.6,
                        "source": "LLM推荐",
                    }
                )
    return out


def biz_weights() -> dict[str, float]:
    """数据闭环：按近 30 天各业务线的均播表现给选题评分加权（-0.42 ~ +0.42）。无数据返回空。"""
    try:
        from . import metrics

        rows = metrics.biz_performance(30)
    except Exception:
        return {}
    total_n = sum(int(r.get("n") or 0) for r in rows)
    total_p = sum(int(r.get("plays") or 0) for r in rows)
    if total_n < 2 or total_p <= 0:
        return {}
    overall = total_p / total_n
    if overall <= 0:
        return {}
    out: dict[str, float] = {}
    for r in rows:
        n = int(r.get("n") or 0)
        biz = r.get("biz") or ""
        if not biz or n < 1:
            continue
        avg = float(r.get("plays") or 0) / n
        ratio = (avg - overall) / overall
        out[biz] = round(max(-0.6, min(0.6, ratio)) * 0.7, 2)
    return out


def generate_daily(day: str, cfg: dict | None = None, force: bool = False) -> int:
    """生成某天的候选选题，并选出前 N 条。返回候选总数。"""
    cfg = cfg or config.load_config()
    have = db.one("SELECT COUNT(*) AS n FROM topics WHERE day=?", (day,))["n"]
    if have and not force:
        return have
    recent = _recent_titles(14) - {t["title"] for t in db.q("SELECT title FROM topics WHERE day=?", (day,))}
    pool = [dict(t) for t in config.TOPIC_SEED if t["title"] not in recent]
    pool += _llm_extra(cfg)
    if not pool:
        pool = [dict(t) for t in config.TOPIC_SEED]
    scored = []
    weights = biz_weights()  # 数据闭环：历史表现好的业务线加分，差线降权
    for t in pool:
        boost = float(weights.get(t.get("biz") or "", 0.0))
        score = round(float(t.get("score", 7.0)) + _jitter(day, t["title"]) + boost, 2)
        scored.append({**t, "score": max(0.1, min(10.0, score)), "boost": boost})
    scored.sort(key=lambda x: -x["score"])
    for t in scored[:12]:
        db.ex(
            "INSERT INTO topics(day,title,angle,biz,score,source,status,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (day, t["title"], t.get("angle", ""), t.get("biz", ""), t["score"], t.get("source", "选题库"), "candidate", db.now()),
        )
    select_daily(day, cfg)
    return len(scored[:12])


def select_daily(day: str, cfg: dict | None = None) -> list[dict]:
    """按分数选出当日 N 条，尽量覆盖不同业务线；已 selected 的保留。"""
    cfg = cfg or config.load_config()
    n = int(cfg.get("publish", {}).get("daily_count", 3))
    selected = db.q("SELECT * FROM topics WHERE day=? AND status='selected' ORDER BY score DESC", (day,))
    if len(selected) >= n:
        return selected[:n]
    cands = db.q("SELECT * FROM topics WHERE day=? AND status='candidate' ORDER BY score DESC", (day,))
    chosen_ids = {t["id"] for t in selected}
    chosen_biz = [t["biz"] for t in selected]
    # 第一轮：优先不同业务线
    for t in cands:
        if len(chosen_ids) >= n:
            break
        if t["biz"] not in chosen_biz:
            db.ex("UPDATE topics SET status='selected' WHERE id=?", (t["id"],))
            chosen_ids.add(t["id"])
            chosen_biz.append(t["biz"])
    # 第二轮：业务线不足时按分数补
    for t in cands:
        if len(chosen_ids) >= n:
            break
        if t["id"] not in chosen_ids:
            db.ex("UPDATE topics SET status='selected' WHERE id=?", (t["id"],))
            chosen_ids.add(t["id"])
    return db.q("SELECT * FROM topics WHERE day=? AND status='selected' ORDER BY score DESC", (day,))


def list_topics(day: str) -> list[dict]:
    rows = db.q("SELECT * FROM topics WHERE day=? ORDER BY (status='selected') DESC, score DESC", (day,))
    for r in rows:
        c = db.one("SELECT id, status FROM contents WHERE topic_id=?", (r["id"],))
        r["content_id"] = c["id"] if c else None
        r["content_status"] = c["status"] if c else ""
    return rows


def regenerate(day: str, cfg: dict | None = None) -> list[dict]:
    """重掷未采用的候选（已选中的保留），若还没产出内容也可整体重选。"""
    cfg = cfg or config.load_config()
    used_contents = db.one("SELECT COUNT(*) AS n FROM contents WHERE day=?", (day,))["n"]
    if used_contents:
        return list_topics(day)  # 当日已产出内容，不重掷，避免编号错乱
    db.ex("DELETE FROM topics WHERE day=?", (day,))
    generate_daily(day, cfg, force=True)
    return list_topics(day)


def adopt(topic_id: int) -> dict:
    t = db.one("SELECT * FROM topics WHERE id=?", (topic_id,))
    if not t:
        return {"ok": False, "error": "选题不存在"}
    if t["status"] == "dropped":
        return {"ok": False, "error": "已丢弃的选题不能采纳"}
    db.ex("UPDATE topics SET status='selected' WHERE id=?", (topic_id,))
    return {"ok": True}


def drop(topic_id: int) -> dict:
    t = db.one("SELECT * FROM topics WHERE id=?", (topic_id,))
    if not t:
        return {"ok": False, "error": "选题不存在"}
    if t["used"]:
        return {"ok": False, "error": "已产出内容，不能丢弃"}
    db.ex("UPDATE topics SET status='dropped' WHERE id=?", (topic_id,))
    return {"ok": True}


def mark_used(topic_id: int) -> None:
    db.ex("UPDATE topics SET used=1, status='used' WHERE id=?", (topic_id,))
