"""AI 成本护栏：每日调用上限、用量台账、生成前确认。

设计原则：
- 只做「刹车」不做「业务」：达到上限 / 未授权 / 开关关闭时，调用方直接跳过 AI，自动回退本地模板，流水线不断供；
- 每一次真正发往服务商的请求都记一笔台账（成功/失败），便于在设置页看到今天用了多少；
- 上限按「调用次数」计（视频按条、图像按张、旁白按句、大模型按次），限额可在设置页调整。
"""
from __future__ import annotations

from . import db
from . import paths  # noqa: F401  （保持与其它 core 模块一致的导入习惯）

KINDS = ["llm", "image", "video", "tts"]
KIND_NAMES = {"llm": "大模型", "image": "AI 配图", "video": "AI 视频", "tts": "旁白配音"}
DEFAULTS = {"llm": 60, "image": 40, "video": 6, "tts": 60}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS ai_usage (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  day TEXT NOT NULL,
  kind TEXT NOT NULL,
  provider TEXT DEFAULT '',
  model TEXT DEFAULT '',
  units REAL DEFAULT 1,
  content_id INTEGER DEFAULT 0,
  status TEXT DEFAULT 'ok',
  note TEXT DEFAULT '',
  created_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_ai_usage_day ON ai_usage(day, kind);
"""


def _ensure() -> None:
    try:
        db.conn().executescript(_SCHEMA)
        db.conn().commit()
    except Exception:
        pass


def guard_cfg(cfg: dict | None) -> dict:
    g = dict((cfg or {}).get("ai_guard") or {})
    g.setdefault("enabled", True)
    g.setdefault("confirm_before_run", False)
    for k in KINDS:
        try:
            g[f"daily_{k}"] = max(0, int(g.get(f"daily_{k}", DEFAULTS[k])))
        except Exception:
            g[f"daily_{k}"] = DEFAULTS[k]
    return g


def limit_of(cfg: dict | None, kind: str) -> int:
    return int(guard_cfg(cfg).get(f"daily_{kind}", DEFAULTS.get(kind, 20)))


def used_today(cfg: dict | None = None, kind: str | None = None) -> dict:
    """今日各类型成功调用次数。"""
    _ensure()
    day = db.today()
    rows = db.q("SELECT kind, COUNT(*) n FROM ai_usage WHERE day=? AND status='ok' GROUP BY kind", (day,))
    out = {k: 0 for k in KINDS}
    for r in rows:
        if r["kind"] in out:
            out[r["kind"]] = int(r["n"] or 0)
    return out if kind is None else {kind: out.get(kind, 0)}


def allowed(cfg: dict | None, kind: str, n: int = 1) -> tuple[bool, str]:
    """是否允许再调用 n 次 kind。未启用护栏时永远允许。"""
    g = guard_cfg(cfg)
    if not g.get("enabled", True):
        return True, ""
    lim = int(g.get(f"daily_{kind}", DEFAULTS.get(kind, 20)))
    used = int(used_today(cfg, kind).get(kind, 0))
    if used + n > lim:
        return False, f"已达今日 {KIND_NAMES.get(kind, kind)} 上限（{used}/{lim}），自动回退本地模板"
    return True, ""


def record(kind: str, provider: str = "", model: str = "", units: float = 1, content_id: int = 0, ok: bool = True, note: str = "") -> None:
    """记一笔 AI 调用台账。"""
    try:
        _ensure()
        db.ex(
            "INSERT INTO ai_usage(day,kind,provider,model,units,content_id,status,note,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (db.today(), kind, str(provider or "")[:40], str(model or "")[:80], float(units or 1), int(content_id or 0),
             "ok" if ok else "failed", str(note or "")[:200], db.now()),
        )
    except Exception:
        pass


def recent(limit: int = 12) -> list[dict]:
    _ensure()
    rows = db.q("SELECT id, day, kind, provider, model, units, content_id, status, note, created_at FROM ai_usage ORDER BY id DESC LIMIT ?", (int(limit),))
    for r in rows:
        r["kind_name"] = KIND_NAMES.get(r["kind"], r["kind"])
    return rows


def summary(cfg: dict | None) -> dict:
    """设置页 / 首页用：限额、今日用量、近 7 天统计与最近记录。"""
    _ensure()
    g = guard_cfg(cfg)
    used = used_today(cfg)
    limits = {k: int(g.get(f"daily_{k}", DEFAULTS[k])) for k in KINDS}
    week = db.q(
        "SELECT day, kind, COUNT(*) n FROM ai_usage WHERE status='ok' AND day >= date('now','localtime','-6 day') GROUP BY day, kind ORDER BY day"
    )
    week_map: dict[str, dict] = {}
    for r in week:
        d = week_map.setdefault(r["day"], {k: 0 for k in KINDS})
        if r["kind"] in d:
            d[r["kind"]] = int(r["n"] or 0)
    failed_today = db.one("SELECT COUNT(*) n FROM ai_usage WHERE day=? AND status='failed'", (db.today(),))["n"]
    return {
        "enabled": bool(g.get("enabled", True)),
        "confirm_before_run": bool(g.get("confirm_before_run", False)),
        "limits": limits,
        "used": used,
        "failed_today": int(failed_today or 0),
        "week": [{"day": d, **v} for d, v in sorted(week_map.items())],
        "recent": recent(10),
        "count": sum(used.values()),
    }


def reset_today() -> dict:
    _ensure()
    db.ex("DELETE FROM ai_usage WHERE day=?", (db.today(),))
    return {"ok": True}
