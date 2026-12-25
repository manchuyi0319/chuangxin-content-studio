"""每日流水线：数据回流 → 选题定稿 → 脚本文案 → 渲染 → 质检闸门 → 上架发布台。"""
from __future__ import annotations

import copy as copymod
import threading
import traceback

from . import config as cfgmod
from . import db, engines, materials, metrics, packer, paths, qc, render, scripts, topics

STEP_NAMES = ["数据回流", "选题定稿", "脚本文案", "渲染成片", "质检闸门", "上架发布台"]

_LOCK = threading.Lock()
_STATE: dict = {"running": False}


def _blank_state(day: str) -> dict:
    return {
        "running": False,
        "day": day,
        "step": 0,
        "steps": [{"name": n, "status": "pending", "detail": ""} for n in STEP_NAMES],
        "percent": 0,
        "message": "等待开始",
        "started_at": "",
        "finished_at": "",
        "error": "",
        "result": {"created": 0, "ready": 0, "failed": 0},
        "log": [],
    }


def snapshot() -> dict:
    with _LOCK:
        return copymod.deepcopy(_STATE)


def _set(step: int | None = None, status: str | None = None, detail: str | None = None, **kw) -> None:
    with _LOCK:
        if step is not None and status:
            _STATE["steps"][step]["status"] = status
            if detail is not None:
                _STATE["steps"][step]["detail"] = detail
            done = sum(1 for s in _STATE["steps"] if s["status"] in ("done", "failed", "skipped"))
            _STATE["percent"] = int(done / len(_STATE["steps"]) * 100)
            _STATE["step"] = step
        if detail is not None and step is None:
            _STATE["message"] = detail
        for k, v in kw.items():
            _STATE[k] = v


def _log(msg: str) -> None:
    with _LOCK:
        _STATE["log"].append(f"{db.now()[11:]}  {msg}")
        _STATE["message"] = msg


def run_sync(day: str | None = None, force: bool = False, trigger: str = "manual", allow_ai: bool = True) -> dict:
    """同步执行一次流水线（api 会在后台线程调用它）。

    allow_ai=False 时本次不调用任何 AI（大模型 / 配图 / 视频 / 旁白），全部走本地模板；
    自动任务在「AI 成本护栏 → 生成前确认」开启时自动降级为 allow_ai=False。
    """
    day = day or db.today()
    cfg = cfgmod.load_config()
    if allow_ai and trigger == "auto" and (cfg.get("ai_guard") or {}).get("confirm_before_run"):
        allow_ai = False
    if not allow_ai:
        cfg = copymod.deepcopy(cfg)
        cfg.setdefault("llm", {})["enabled"] = False
        vis = cfg.setdefault("visual", {})
        if isinstance(vis.get("image"), dict):
            vis["image"]["enabled"] = False
        if isinstance(vis.get("video"), dict):
            vis["video"]["enabled"] = False
        cfg.setdefault("tts", {})["enabled"] = False
    cfg["_allow_ai"] = bool(allow_ai)
    started = db.now()
    with _LOCK:
        _STATE.clear()
        _STATE.update(_blank_state(day))
        _STATE["running"] = True
        _STATE["started_at"] = started
    created = ready = failed = 0
    run_id = db.ex("INSERT INTO runs(day,kind,status,detail,started_at) VALUES(?,?,?,?,?)", (day, "pipeline", "running", trigger, started))
    try:
        # 0) 准备：刷新素材索引 + 清理 force
        if force:
            pub = db.q("SELECT id FROM contents WHERE day=? AND status='published'", (day,))
            keep = {r["id"] for r in pub}
            import shutil as _sh
            for r in db.q("SELECT id FROM contents WHERE day=?", (day,)):
                if r["id"] not in keep:
                    db.ex("DELETE FROM contents WHERE id=?", (r["id"],))
                    _d = paths.workspace() / "outbox" / day / f"c{r['id']:04d}"
                    if _d.exists():
                        _sh.rmtree(_d, ignore_errors=True)
            db.ex("UPDATE topics SET used=0, status='selected' WHERE day=? AND status='used'", (day,))
        materials.scan(cfg)

        # 1) 数据回流：把麦田已采集的数据同步进看板（只读本地库，不联网、不阻塞）
        _set(0, "running", "检查数据源")
        try:
            from . import maitian as _mt

            imp = _mt.import_metrics(cfg)
        except Exception:  # noqa: BLE001
            imp = {"ok": False}
        if imp.get("ok") and imp.get("total", 0) > 0:
            _log(f"已从麦田同步 {imp.get('total', 0)} 行数据（匹配内容 {imp.get('matched', 0)} 条）")
            _set(0, "done", f"麦田已同步 {imp.get('total', 0)} 行；匹配 {imp.get('matched', 0)} 条内容")
        else:
            try:
                from . import maitian as _mt

                mt_ready = _mt.status(cfg).get("ready")
            except Exception:  # noqa: BLE001
                mt_ready = False
            if mt_ready:
                _set(0, "done", "麦田已就绪（尚未采集）；数据走 CSV 兜底，不阻塞")
            else:
                _set(0, "done", "麦田未启用，数据走 CSV 导入（不阻塞流水线）")

        # 2) 选题定稿
        _set(1, "running", "生成 / 选取今日选题")
        topics.generate_daily(day, cfg)
        selected = topics.select_daily(day, cfg)
        n_target = int(cfg.get("publish", {}).get("daily_count", 3))
        selected = selected[:n_target]
        _log(f"今日选题 {len(selected)} 条：" + "、".join(t["title"][:14] for t in selected))
        _set(1, "done", f"已定稿 {len(selected)} 条：" + " / ".join(t["biz"] for t in selected))

        # 3) 脚本文案（为尚未产出的选题建内容行）
        _set(2, "running", "生成脚本与三平台文案")
        type_seq = ["clip", "theme", "card"]
        for i, t in enumerate(selected):
            slot = i + 1
            exist = db.one("SELECT id FROM contents WHERE day=? AND slot=?", (day, slot))
            if exist:
                continue
            built = scripts.build(t, cfg)
            ctype = type_seq[i] if i < len(type_seq) else "theme"
            cid = db.ex(
                """INSERT INTO contents(day,topic_id,slot,type,biz,title,cover_text,ai_notice,status,ai_generated,script,copy_json,platforms,created_at,updated_at)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (day, t["id"], slot, ctype, t["biz"], built["title"], built["cover_text"], built["ai_notice"],
                 "draft", 1, built["script"], db.jdumps(built["copy"]), db.jdumps(list(cfgmod.PLATFORMS.keys())), db.now(), db.now()),
            )
            topics.mark_used(t["id"])
            created += 1
        _log(f"新建内容 {created} 条")
        _set(2, "done", f"新建 {created} 条脚本与文案")

        # 4) 渲染成片
        todo = db.q("SELECT * FROM contents WHERE day=? AND status NOT IN ('published','skipped') ORDER BY slot", (day,))
        _set(3, "running", f"渲染 {len(todo)} 条内容")
        for idx, c in enumerate(todo):
            _log(f"渲染 [{idx + 1}/{len(todo)}] {c['title'][:18]}")
            db.ex("UPDATE contents SET status='rendering', updated_at=? WHERE id=?", (db.now(), c["id"]))
            res = render.render_content(c["id"], cfg)
            if not res.get("ok"):
                db.ex("UPDATE contents SET status='failed', error=?, updated_at=? WHERE id=?", (str(res.get("error"))[:500], db.now(), c["id"]))
                failed += 1
                _log(f"渲染失败：{res.get('error')}")
                continue
            db.ex(
                """UPDATE contents SET type=?, video_path=?, cover_path=?, cards_json=?, duration=?, size_kb=?, width=?, height=?,
                   material_ids=?, source_note=?, updated_at=? WHERE id=?""",
                (res.get("type_used", c["type"]), res.get("video_path", ""), res.get("cover_path", ""),
                 db.jdumps(res.get("cards", [])), res.get("duration", 0), res.get("size_kb", 0),
                 res.get("width", 1080), res.get("height", 1920), db.jdumps(res.get("material_ids", [])),
                 res.get("source_note", ""), db.now(), c["id"]),
            )
        _set(3, "done", f"完成 {len(todo) - failed}/{len(todo)} 条渲染")

        # 5) 质检闸门（未通过自动改稿重做，最多 2 次）
        _set(4, "running", "质检中")
        drafts = db.q("SELECT * FROM contents WHERE day=? AND status NOT IN ('published','skipped','failed') ORDER BY slot", (day,))
        for c in drafts:
            attempts = 0
            while True:
                cur = db.one("SELECT * FROM contents WHERE id=?", (c["id"],))
                res = qc.check(cur)
                if res["passed"]:
                    db.ex("UPDATE contents SET status='ready', qc_json=?, qc_passed=1, qc_attempts=?, error='', updated_at=? WHERE id=?",
                          (db.jdumps(res), attempts, db.now(), c["id"]))
                    ready += 1
                    _log(f"质检通过 {res['score']}：{cur['title'][:18]}")
                    break
                bad = [x["name"] for x in res["checks"] if not x["ok"]]
                if attempts >= 2:
                    db.ex("UPDATE contents SET status='qc_failed', qc_json=?, qc_passed=0, qc_attempts=?, error=?, updated_at=? WHERE id=?",
                          (db.jdumps(res), attempts, "质检未通过：" + "、".join(bad), db.now(), c["id"]))
                    failed += 1
                    _log(f"质检未通过（已重做 {attempts} 次）：{cur['title'][:16]} → {'、'.join(bad)}")
                    break
                attempts += 1
                _log(f"质检拦截（{'、'.join(bad)}），第 {attempts} 次改稿重做")
                # 改稿：先换一版文案，再对同质化/标题类问题补充差异化标题
                t = db.one("SELECT * FROM topics WHERE id=?", (cur["topic_id"],)) or {"title": cur["title"], "biz": cur["biz"], "angle": ""}
                built = scripts.build(t, cfg, variant=attempts)
                new_title = built["title"]
                if any(x["key"] == "homogenize" for x in res["checks"] if not x["ok"]):
                    suffix = scripts.SUFFIX[attempts % len(scripts.SUFFIX)] or "｜新版"
                    if not new_title.endswith(suffix):
                        new_title = new_title + suffix
                db.ex("UPDATE contents SET title=?, cover_text=?, ai_notice=?, script=?, copy_json=?, qc_attempts=?, updated_at=? WHERE id=?",
                      (new_title, built["cover_text"], built["ai_notice"], built["script"], db.jdumps(built["copy"]), attempts, db.now(), c["id"]))
                rr = render.render_content(c["id"], cfg)
                if not rr.get("ok"):
                    db.ex("UPDATE contents SET status='failed', error=?, updated_at=? WHERE id=?", (str(rr.get("error"))[:400], db.now(), c["id"]))
                    failed += 1
                    break
        _set(4, "done", f"通过 {ready} 条，失败 {failed} 条")

        # 6) 上架发布台
        _set(5, "running", "装配发布包")
        for r in db.q("SELECT * FROM contents WHERE day=? AND status='ready'", (day,)):
            packer.build(r)
        _set(5, "done", f"{ready} 条已上架「今日发布」")

        result = {"created": created, "ready": ready, "failed": failed}
        with _LOCK:
            _STATE["result"] = result
            _STATE["percent"] = 100
            _STATE["message"] = f"今日就绪 {ready} 条" + (f"，失败 {failed} 条（见异常）" if failed else "")
        detail = db.jdumps(result)
        db.ex("UPDATE runs SET status=?, detail=?, finished_at=? WHERE id=?", ("ok" if failed == 0 else "partial", detail, db.now(), run_id))
        return result
    except Exception as e:  # noqa: BLE001
        tb = traceback.format_exc(limit=4)
        with _LOCK:
            _STATE["error"] = f"{type(e).__name__}: {e}"
            _STATE["message"] = "流水线异常：" + str(e)
        db.ex("UPDATE runs SET status='error', detail=?, finished_at=? WHERE id=?", (tb[-800:], db.now(), run_id))
        return {"error": str(e)}
    finally:
        with _LOCK:
            _STATE["running"] = False
            _STATE["finished_at"] = db.now()
        db.kv_set("last_run_day", day)


def start(day: str | None = None, force: bool = False, trigger: str = "manual", allow_ai: bool = True) -> dict:
    """从后台线程启动流水线；如果正在运行则拒绝重复启动。"""
    with _LOCK:
        if _STATE.get("running"):
            return {"ok": False, "error": "流水线正在运行"}
    day = day or db.today()

    def _runner():
        run_sync(day, force=force, trigger=trigger, allow_ai=allow_ai)

    threading.Thread(target=_runner, name="cx-pipeline", daemon=True).start()
    return {"ok": True, "day": day}


def last_ready_count(day: str) -> int:
    return db.one("SELECT COUNT(*) n FROM contents WHERE day=? AND status IN ('ready','published')", (day,))["n"]


def retry_one(cid: int) -> dict:
    """单条重试：重新渲染并过质检闸门（不重跑整天流水线）。"""
    cfg = cfgmod.load_config()
    row = db.one("SELECT * FROM contents WHERE id=?", (cid,))
    if not row:
        return {"ok": False, "error": "内容不存在"}
    if row["status"] == "published":
        return {"ok": False, "error": "已发布内容不能重做"}
    if snapshot().get("running"):
        return {"ok": False, "error": "流水线正在运行，请稍后再试"}
    day = row["day"]
    db.ex("UPDATE contents SET status='rendering', error='', updated_at=? WHERE id=?", (db.now(), cid))
    attempts = 0
    while True:
        cur = db.one("SELECT * FROM contents WHERE id=?", (cid,))
        res = render.render_content(cid, cfg)
        if not res.get("ok"):
            db.ex("UPDATE contents SET status='failed', error=?, updated_at=? WHERE id=?", (str(res.get("error"))[:500], db.now(), cid))
            return {"ok": False, "status": "failed", "error": str(res.get("error"))}
        db.ex(
            """UPDATE contents SET type=?, video_path=?, cover_path=?, cards_json=?, duration=?, size_kb=?, width=?, height=?,
               material_ids=?, source_note=?, updated_at=? WHERE id=?""",
            (res.get("type_used", cur["type"]), res.get("video_path", ""), res.get("cover_path", ""),
             db.jdumps(res.get("cards", [])), res.get("duration", 0), res.get("size_kb", 0),
             res.get("width", 1080), res.get("height", 1920), db.jdumps(res.get("material_ids", [])),
             res.get("source_note", ""), db.now(), cid),
        )
        cur = db.one("SELECT * FROM contents WHERE id=?", (cid,))
        qres = qc.check(cur)
        if qres["passed"]:
            db.ex("UPDATE contents SET status='ready', qc_json=?, qc_passed=1, qc_attempts=?, error='', updated_at=? WHERE id=?",
                  (db.jdumps(qres), attempts, db.now(), cid))
            packer.build(db.one("SELECT * FROM contents WHERE id=?", (cid,)))
            return {"ok": True, "status": "ready", "score": qres["score"], "qc": qres}
        bad = [x["name"] for x in qres["checks"] if not x["ok"]]
        if attempts >= 2:
            db.ex("UPDATE contents SET status='qc_failed', qc_json=?, qc_passed=0, qc_attempts=?, error=?, updated_at=? WHERE id=?",
                  (db.jdumps(qres), attempts, "质检未通过：" + "、".join(bad), db.now(), cid))
            return {"ok": False, "status": "qc_failed", "error": "质检未通过：" + "、".join(bad), "qc": qres}
        attempts += 1
        t = db.one("SELECT * FROM topics WHERE id=?", (cur["topic_id"],)) or {"title": cur["title"], "biz": cur["biz"], "angle": ""}
        built = scripts.build(t, cfg, variant=attempts)
        new_title = built["title"]
        if any(x["key"] == "homogenize" for x in qres["checks"] if not x["ok"]):
            suffix = scripts.SUFFIX[attempts % len(scripts.SUFFIX)] or "｜新版"
            if not new_title.endswith(suffix):
                new_title = new_title + suffix
        db.ex("UPDATE contents SET title=?, cover_text=?, ai_notice=?, script=?, copy_json=?, qc_attempts=?, updated_at=? WHERE id=?",
              (new_title, built["cover_text"], built["ai_notice"], built["script"], db.jdumps(built["copy"]), attempts, db.now(), cid))
