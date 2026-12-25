"""SQLite 访问层：单文件 ops.sqlite，位于 workspace/data/。"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime
from typing import Any, Iterable

from . import paths

_local = threading.local()

SCHEMA = """
CREATE TABLE IF NOT EXISTS topics (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  day TEXT NOT NULL,
  title TEXT NOT NULL,
  angle TEXT DEFAULT '',
  biz TEXT DEFAULT '',
  score REAL DEFAULT 0,
  source TEXT DEFAULT '选题库',
  status TEXT DEFAULT 'candidate',   -- candidate / selected / used / dropped
  used INTEGER DEFAULT 0,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS contents (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  day TEXT NOT NULL,
  topic_id INTEGER,
  slot INTEGER DEFAULT 1,
  type TEXT DEFAULT 'theme',          -- clip / theme / card
  biz TEXT DEFAULT '',
  title TEXT DEFAULT '',
  cover_text TEXT DEFAULT '',
  ai_notice TEXT DEFAULT '',
  status TEXT DEFAULT 'draft',        -- draft / rendering / qc_failed / ready / published / skipped / failed
  ai_generated INTEGER DEFAULT 1,
  script TEXT DEFAULT '',
  copy_json TEXT DEFAULT '{}',
  platforms TEXT DEFAULT '["douyin","shipinhao","xiaohongshu"]',
  material_ids TEXT DEFAULT '[]',
  source_note TEXT DEFAULT '',
  video_path TEXT DEFAULT '',
  cover_path TEXT DEFAULT '',
  cards_json TEXT DEFAULT '[]',
  duration REAL DEFAULT 0,
  size_kb INTEGER DEFAULT 0,
  width INTEGER DEFAULT 1080,
  height INTEGER DEFAULT 1920,
  qc_json TEXT DEFAULT '{}',
  qc_passed INTEGER DEFAULT 0,
  qc_attempts INTEGER DEFAULT 0,
  published_at TEXT DEFAULT '',
  publish_url TEXT DEFAULT '',
  plan_time TEXT DEFAULT '',          -- 发布排期时间 HH:MM（发布排期清单用）
  error TEXT DEFAULT '',
  created_at TEXT,
  updated_at TEXT,
  UNIQUE(day, slot)
);
CREATE TABLE IF NOT EXISTS materials (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  path TEXT UNIQUE NOT NULL,
  title TEXT DEFAULT '',
  kind TEXT DEFAULT 'video',          -- video / image / audio
  duration REAL DEFAULT 0,
  size_kb INTEGER DEFAULT 0,
  width INTEGER DEFAULT 0,
  height INTEGER DEFAULT 0,
  source TEXT DEFAULT '自有',
  biz TEXT DEFAULT '品牌',
  authorized INTEGER DEFAULT 0,
  desensitized INTEGER DEFAULT 0,
  tags TEXT DEFAULT '',
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS metrics (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  content_id INTEGER DEFAULT 0,
  day TEXT NOT NULL,
  platform TEXT DEFAULT '',
  title TEXT DEFAULT '',
  plays INTEGER DEFAULT 0,
  likes INTEGER DEFAULT 0,
  comments INTEGER DEFAULT 0,
  saves INTEGER DEFAULT 0,
  leads INTEGER DEFAULT 0,
  collected_at TEXT,
  source TEXT DEFAULT 'csv',        -- csv / maitian_account / maitian_episode / manual
  external_id TEXT DEFAULT ''       -- 幂等导入键
);
CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  day TEXT,
  kind TEXT DEFAULT 'pipeline',
  status TEXT DEFAULT 'ok',
  detail TEXT DEFAULT '',
  started_at TEXT,
  finished_at TEXT
);
CREATE TABLE IF NOT EXISTS ai_usage (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  day TEXT NOT NULL,
  kind TEXT NOT NULL,               -- llm / image / video / tts
  provider TEXT DEFAULT '',
  model TEXT DEFAULT '',
  units REAL DEFAULT 1,
  content_id INTEGER DEFAULT 0,
  status TEXT DEFAULT 'ok',         -- ok / failed
  note TEXT DEFAULT '',
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS kv (
  key TEXT PRIMARY KEY,
  value TEXT
);
"""


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def conn() -> sqlite3.Connection:
    c = getattr(_local, "conn", None)
    if c is None:
        paths.db_path().parent.mkdir(parents=True, exist_ok=True)
        c = sqlite3.connect(str(paths.db_path()), timeout=30, check_same_thread=False)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA synchronous=NORMAL")
        _local.conn = c
    return c


def init_db() -> None:
    c = conn()
    c.executescript(SCHEMA)
    # 老库补列（metrics 数据来源与幂等键）
    try:
        cols = {r[1] for r in c.execute("PRAGMA table_info(metrics)").fetchall()}
        if "source" not in cols:
            c.execute("ALTER TABLE metrics ADD COLUMN source TEXT DEFAULT 'csv'")
        if "external_id" not in cols:
            c.execute("ALTER TABLE metrics ADD COLUMN external_id TEXT DEFAULT ''")
        c.execute("CREATE INDEX IF NOT EXISTS idx_metrics_source ON metrics(source, external_id)")
    except Exception:
        pass
    # 老库补列（内容排期时间）
    try:
        ccols = {r[1] for r in c.execute("PRAGMA table_info(contents)").fetchall()}
        if "plan_time" not in ccols:
            c.execute("ALTER TABLE contents ADD COLUMN plan_time TEXT DEFAULT ''")
    except Exception:
        pass
    c.commit()


def q(sql: str, params: Iterable[Any] = ()) -> list[dict]:
    cur = conn().execute(sql, tuple(params))
    return [dict(r) for r in cur.fetchall()]


def one(sql: str, params: Iterable[Any] = ()) -> dict | None:
    r = conn().execute(sql, tuple(params)).fetchone()
    return dict(r) if r else None


def ex(sql: str, params: Iterable[Any] = ()) -> int:
    cur = conn().execute(sql, tuple(params))
    conn().commit()
    return cur.lastrowid


def kv_get(key: str, default: str = "") -> str:
    r = one("SELECT value FROM kv WHERE key=?", (key,))
    return r["value"] if r else default


def kv_set(key: str, value: str) -> None:
    ex("INSERT INTO kv(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))


def jloads(text: str, default: Any = None) -> Any:
    try:
        return json.loads(text) if text else default
    except Exception:
        return default if default is not None else {}


def jdumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False)
