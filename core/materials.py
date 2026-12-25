"""素材库：扫描、索引、授权/脱敏标记。只读引用原文件，不复制大视频。"""
from __future__ import annotations

import hashlib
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


def scan(cfg: dict | None = None) -> dict:
    """扫描配置里的素材目录，写入 materials 表。返回统计。"""
    cfg = cfg or cfgmod.load_config()
    added = updated = 0
    skipped = 0
    now = db.now()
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
            existing = db.one("SELECT id FROM materials WHERE path=?", (ap,))
            if existing:
                skipped += 1
                continue
            title = p.stem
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
            size_kb = int(p.stat().st_size / 1024) if p.exists() else 0
            source = spec.get("source", "自有")
            fid = db.ex("""
                INSERT INTO materials(path,title,kind,duration,size_kb,width,height,source,biz,authorized,desensitized,tags,created_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (ap, title, kind, round(duration, 1), size_kb, w, h, source, spec.get("biz", "品牌"),
                  1 if source == "自有" else 0, 1 if source == "自有" else 0, spec.get("tags", ""), now))
            if kind == "image":
                _thumb_for_image(p, fid)
            added += 1
    return {"added": added, "skipped": skipped, "updated": updated}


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


def material_digest(ids: list[int]) -> str:
    raw = ",".join(str(i) for i in sorted(ids))
    return hashlib.md5(raw.encode()).hexdigest()[:12]
