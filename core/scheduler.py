"""后台调度：每日定时流水线 + 更新轮询 + 收件箱监听。"""
from __future__ import annotations

import threading
import time
from datetime import datetime

from . import config as cfgmod
from . import db, pipeline, updater

EXIT_REQUESTED = {"value": False}
LAST_UPDATE_POLL = {"ts": 0.0}


def _check_daily(cfg: dict) -> None:
    now = datetime.now()
    day = now.strftime("%Y-%m-%d")
    t = (cfg.get("schedule", {}) or {}).get("daily_time", "06:30")
    if now.strftime("%H:%M") < t:
        return
    if db.kv_get("auto_day") == day:
        return
    # 当天已有内容（手动跑过）则不重复自动跑
    if db.one("SELECT COUNT(*) n FROM contents WHERE day=?", (day,))["n"] > 0:
        db.kv_set("auto_day", day)
        return
    if pipeline.snapshot().get("running"):
        return
    db.kv_set("auto_day", day)
    pipeline.start(day=day, force=False, trigger="auto")


def _check_update(cfg: dict) -> None:
    u = cfg.get("update", {}) or {}
    if not u.get("auto", True):
        return
    mins = max(1, int(u.get("poll_minutes", 5) or 5))
    now = time.time()
    if now - LAST_UPDATE_POLL["ts"] < mins * 60:
        return
    LAST_UPDATE_POLL["ts"] = now
    try:
        idle = not pipeline.snapshot().get("running")
        updater.check_update(cfg, apply=bool(u.get("apply_on_idle", True)) and idle)
        if getattr(updater, "exit_requested", False):
            EXIT_REQUESTED["value"] = True
    except Exception:
        pass


def loop() -> None:
    # 启动后先等几秒，避免与首屏加载抢资源
    time.sleep(4)
    while True:
        try:
            cfg = cfgmod.load_config()
            _check_daily(cfg)
            _check_update(cfg)
        except Exception:
            pass
        time.sleep(15)


def start() -> threading.Thread:
    t = threading.Thread(target=loop, name="cx-scheduler", daemon=True)
    t.start()
    return t
