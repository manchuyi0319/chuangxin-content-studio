"""素材库：扫描、索引、授权/脱敏标记，以及按内容语义匹配素材。只读引用原文件，不复制大视频。"""
from __future__ import annotations

import hashlib
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import config as cfgmod
from . import db, engines, paths

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".aac"}


def _kind(p: Path) -> str | None:
    s = p.suffix.lower()
    if s in VIDEO_EXT:
        return "video"
    if s in IMAGE_EXT:
        return "image"
    if s in AUDIO_EXT:
        return "audio"
    return None


def _thumb_for_image(p: Path, mid: int) -> str:
    """为图片生成 320px 缩略图（workspace/assets/thumbs/）。失败返回空串。"""
    try:
        from PIL import Image

        out_dir = paths.workspace() / "assets" / "thumbs"
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"m{mid}.jpg"
        if out.exists():
            return out.relative_to(paths.workspace()).as_posix()
        with Image.open(p) as im:
            im = im.convert("RGB")
            im.thumbnail((360, 360))
            im.save(out, "JPEG", quality=80)
        return out.relative_to(paths.workspace()).as_posix()
    except Exception:
        return ""


def _probe_material(job: tuple) -> dict:
    """线程池里执行的探测（ffmpeg / PIL，不碰数据库）。"""
    p, ap, kind, spec = job
    duration, w, h = 0.0, 0, 0
    try:
        if kind == "video":
            info = engines.probe(ap)
            duration, w, h = info["duration"], info["width"], info["height"]
        elif kind == "image":
            from PIL import Image

            with Image.open(p) as im:
                w, h = im.size
    except Exception:
        pass
    try:
        size_kb = int(p.stat().st_size / 1024) if p.exists() else 0
    except Exception:
        size_kb = 0
    source = spec.get("source", "自有")
    return {
        "path": ap, "title": p.stem, "kind": kind, "duration": round(duration, 1), "size_kb": size_kb,
        "width": w, "height": h, "source": source, "biz": spec.get("biz", "品牌"),
        "authorized": 1 if source == "自有" else 0, "desensitized": 1 if source == "自有" else 0,
        "tags": spec.get("tags", ""), "created_at": db.now(),
    }


def scan(cfg: dict | None = None) -> dict:
    """扫描配置里的素材目录，写入 materials 表（多目录并发探测，结果按序入库）。返回统计。"""
    cfg = cfg or cfgmod.load_config()
    existing = {r["path"] for r in db.q("SELECT path FROM materials")}
    jobs: list[tuple] = []
    skipped = 0
    for spec in cfg.get("material_dirs", []):
        base = Path(spec.get("path", ""))
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if not p.is_file() or p.name.startswith("."):
                continue
            kind = _kind(p)
            if not kind:
                continue
            ap = str(p.resolve()).replace("\\", "/")
            if ap in existing:
                skipped += 1
                continue
            existing.add(ap)
            jobs.append((p, ap, kind, spec))
    added = 0
    if jobs:
        workers = min(4, len(jobs))
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="cx-probe") as ex:
            rows = list(ex.map(_probe_material, jobs))
        for r in rows:
            fid = db.ex(
                """
                INSERT INTO materials(path,title,kind,duration,size_kb,width,height,source,biz,authorized,desensitized,tags,created_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (r["path"], r["title"], r["kind"], r["duration"], r["size_kb"], r["width"], r["height"], r["source"], r["biz"],
                 r["authorized"], r["desensitized"], r["tags"], r["created_at"]),
            )
            if r["kind"] == "image":
                _thumb_for_image(Path(r["path"]), fid)
            added += 1
    return {"added": added, "skipped": skipped, "updated": 0}


def add_folder(folder: str, biz: str = "其他", source: str = "客户", tags: str = "") -> dict:
    """把一个新文件夹加入素材目录并扫描。"""
    p = Path(folder)
    if not p.exists():
        return {"ok": False, "error": "目录不存在"}
    cfg = cfgmod.load_config()
    dirs = cfg.get("material_dirs", [])
    ap = str(p.resolve()).replace("\\", "/")
    if not any(d.get("path") == ap for d in dirs):
        dirs.append({"path": ap, "source": source, "biz": biz, "tags": tags})
        cfg["material_dirs"] = dirs
        cfgmod.save_config(cfg)
    res = scan(cfg)
    return {"ok": True, **res}


def list_materials(filters: dict | None = None) -> list[dict]:
    filters = filters or {}
    rows = db.q("SELECT * FROM materials ORDER BY id DESC")
    out = []
    for r in rows:
        if filters.get("kind") and r["kind"] != filters["kind"]:
            continue
        if filters.get("lossless") == "authorized" and not r["authorized"]:
            continue
        if filters.get("lossless") == "desensitized" and not r["desensitized"]:
            continue
        r["thumb"] = ""
        if r["kind"] == "image":
            t = paths.workspace() / "assets" / "thumbs" / f"m{r['id']}.jpg"
            if t.exists():
                r["thumb"] = f"{r['id']}"
        out.append(r)
    return out


def update_material(mid: int, field: str, value: int | str) -> dict:
    if field not in ("authorized", "desensitized", "biz", "source", "tags"):
        return {"ok": False, "error": "字段不允许修改"}
    if field in ("authorized", "desensitized"):
        value = 1 if value else 0
    db.ex(f"UPDATE materials SET {field}=? WHERE id=?", (value, mid))
    return {"ok": True}


def find_clip_sources(cfg: dict) -> list[dict]:
    """可作为切片原料的长视频：已授权、时长 ≥ 60 秒的自有视频，优先 AI动漫/短剧/成片。"""
    rows = db.q("SELECT * FROM materials WHERE kind='video' AND authorized=1 AND desensitized=1 AND duration>=60 ORDER BY duration DESC")
    return rows


def find_images(cfg: dict) -> list[dict]:
    return db.q("SELECT * FROM materials WHERE kind='image' AND authorized=1 AND desensitized=1 ORDER BY id DESC")


# ------------------------------ 素材 × 内容 语义匹配 ------------------------------

_STOP = set("的了是在和与及为把被让给到从对就都也很还又有这那一个我们你们他们可以什么怎么如何为什么吗呢吧啊哦要会能就才再更最")


def _bigrams(text: str) -> set[str]:
    """把中文切成二字组 + 英文数字词，作为轻量关键词集合（不引入分词依赖）。"""
    t = re.sub(r"[\s#【】\[\]（）()「」『』《》·\-—|｜!！?？，,。.：:；;\"'“”‘’、/\\]+", "", str(text or "").lower())
    grams: set[str] = set()
    for seg in re.findall(r"[\u4e00-\u9fff]+", t):
        for i in range(len(seg) - 1):
            g = seg[i : i + 2]
            if g[0] in _STOP or g[1] in _STOP:
                continue
            grams.add(g)
    for w in re.findall(r"[a-z0-9]{2,}", t):
        grams.add(w)
    return grams


def score_material(mat: dict, title: str = "", biz: str = "", script: str = "") -> tuple[float, list[str]]:
    """素材与内容的语义相关度：标题/脚本 与 素材名/标签 的二字组重合；同业务线/标签命中另加小权重。

    注意：不把业务线名字本身放进二字组，避免「同属招生AIGC」就把任意招商选题误匹配成动漫素材。
    """
    topic_text = f"{title} {str(script)[:120]}"
    mat_text = f"{mat.get('title') or ''} {mat.get('tags') or ''}"
    inter = _bigrams(topic_text) & _bigrams(mat_text)
    score = len(inter) * 1.2
    if biz and mat.get("biz") and mat.get("biz") == biz:
        score += 0.5
    for tg in re.split(r"[,，、\s]+", str(mat.get("tags") or "")):
        if tg and len(tg) >= 2 and tg in topic_text:
            score += 1.0
    return round(score, 2), sorted(inter)[:4]


def pick_clip_source(srcs: list[dict], content: dict, day: str = "", cid: int = 0) -> tuple[dict | None, str]:
    """为内容挑选切片素材：优先语义匹配（相关度最高者，同分按日期稳定轮换），无信号时按哈希轮换。

    返回 (素材行, 匹配说明)；说明为空表示走兜底轮换（非语义命中）。
    """
    if not srcs:
        return None, ""
    title = content.get("title") or ""
    biz = content.get("biz") or ""
    script = content.get("script") or ""
    scored = []
    for m in srcs:
        sc, hits = score_material(m, title, biz, script)
        scored.append({"m": m, "sc": sc, "hits": hits})
    top = max(s["sc"] for s in scored)
    if top >= 1.2:
        best = [s for s in scored if s["sc"] >= top - 0.01]
        h = int(hashlib.md5(f"{day}-{cid}-{title}".encode("utf-8")).hexdigest()[:6], 16) % len(best)
        pick = best[h]
        kw = "、".join(pick["hits"][:3])
        return pick["m"], (f"语义匹配：{kw}" if kw else f"语义匹配（{pick['m'].get('biz') or ''}）")
    h = int(hashlib.md5(f"{day}-{cid}".encode("utf-8")).hexdigest()[:6], 16) % len(srcs)
    return srcs[h], ""


def material_digest(ids: list[int]) -> str:
    raw = ",".join(str(i) for i in sorted(ids))
    return hashlib.md5(raw.encode()).hexdigest()[:12]
