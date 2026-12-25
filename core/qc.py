"""质检闸门：7 项硬拦截（AI 标识 / 价格口径 / 禁用词 / 事实查库 / 脱敏 / 同质化 / 平台规格）。

不提供静默放行开关；未通过一律不能进入「今日发布」。
"""
from __future__ import annotations

import difflib
import hashlib
import re
from pathlib import Path

from . import config as cfgmod
from . import db, engines, paths

CHECK_NAMES = [
    ("ai_label", "AI 标识"),
    ("price", "价格口径"),
    ("promise", "禁用词 / 承诺"),
    ("fact", "事实查库"),
    ("desensitize", "素材授权与脱敏"),
    ("homogenize", "近 30 天同质化"),
    ("spec", "平台规格"),
]


def _all_texts(cont: dict) -> list[tuple[str, str]]:
    """收集需要过闸门的文本 (位置, 内容)。"""
    out: list[tuple[str, str]] = []
    copy = db.jloads(cont.get("copy_json") or "{}", {})
    for pf, c in (copy or {}).items():
        if not isinstance(c, dict):
            continue
        for k in ("title", "body", "hashtags", "first_comment"):
            out.append((f"{pf}.{k}", str(c.get(k, ""))))
    out.append(("title", str(cont.get("title", ""))))
    out.append(("cover_text", str(cont.get("cover_text", ""))))
    out.append(("script", str(cont.get("script", ""))))
    out.append(("ai_notice", str(cont.get("ai_notice", ""))))
    return out


def _check_ai_label(cont: dict, texts: list[tuple[str, str]]) -> tuple[bool, str]:
    if not cont.get("ai_generated"):
        return True, "非 AI 生成内容"
    notice = cont.get("ai_notice") or ""
    if "AI" not in notice:
        return False, "缺少 AI 声明文案"
    copy = db.jloads(cont.get("copy_json") or "{}", {})
    missing = [pf for pf, c in copy.items() if "AI" not in str(c.get("body", ""))]
    if missing:
        return False, "正文缺 AI 声明：" + "、".join(missing)
    td = paths.workspace() / "outbox" / cont["day"] / f"c{cont['id']:04d}"
    if cont.get("type") == "card":
        if not (td / "cards" / "card_1.png").exists():
            return False, "图文卡缺 AI 角标产物"
    else:
        if not (td / "overlay.png").exists():
            return False, "视频缺 AI 标识叠加层"
    return True, "显式角标 + 文案声明齐全"


def _check_price(texts: list[tuple[str, str]]) -> tuple[bool, str]:
    hits = []
    for loc, txt in texts:
        for pat in cfgmod.INTERNAL_PRICE_PATTERNS:
            if re.search(pat, txt):
                hits.append(f"{loc}:{pat}")
    if hits:
        return False, "出现价格敏感词：" + "；".join(hits[:3])
    # 价格数字白名单：只允许公开对外价；任何其它 4–5 位价格数字（含千分位写法）一律拦截；19xx/20xx 视为年份放行
    allowed = set(cfgmod.PUBLIC_PRICES)
    num_re = re.compile(r"(?<![\d.])(\d{1,3}(?:[,，]\d{3})+|\d{4,5})(?![\d.])")
    for loc, txt in texts:
        for m in num_re.finditer(txt):
            raw = m.group(1)
            norm = raw.replace(",", "").replace("，", "")
            if norm in allowed:
                continue
            if len(norm) == 4 and norm.isdigit() and 1900 <= int(norm) <= 2099:
                continue  # 年份
            return False, f"{loc} 出现未授权价格数字 {raw}"
    # 若出现「N 元」价格，只能是三个对外价之一（兼容 3 位数）
    for loc, txt in texts:
        for m in re.finditer(r"(?<![\d,，])(\d{3,6})\s*元", txt):
            if m.group(1) not in allowed:
                return False, f"{loc} 出现未授权价格 {m.group(1)}"
    return True, "未出现内部价或未授权价格"


def _check_promise(texts: list[tuple[str, str]]) -> tuple[bool, str]:
    found = set()
    for _, txt in texts:
        for w in cfgmod.FORBIDDEN_WORDS:
            if w in txt:
                found.add(w)
    if found:
        return False, "出现禁用词：" + "、".join(sorted(found)[:5])
    return True, "无承诺/夸大词"


def _check_fact(texts: list[tuple[str, str]]) -> tuple[bool, str]:
    noun_map = {"条政策": "政策", "部作品": "作品", "个板块": "板块", "个基地": "基地", "所高校": "高校", "家企业": "企业", "名学员": "学员"}
    bad = []
    seen = []
    for loc, txt in texts:
        for m in re.finditer(r"(\d+)\s*(条政策|部作品|个板块|个基地|所高校|家企业|名学员)", txt):
            n, unit = int(m.group(1)), m.group(2)
            key = noun_map[unit]
            seen.append(f"{key}={n}")
            if key in cfgmod.FACTS and cfgmod.FACTS[key] != n:
                bad.append(f"{loc}:{m.group(0)}（事实库为 {cfgmod.FACTS[key]}）")
    if bad:
        return False, "；".join(bad[:3])
    return True, ("数字断言与事实库一致" if seen else "无数字断言")


def _check_desensitize(cont: dict) -> tuple[bool, str]:
    ids = db.jloads(cont.get("material_ids") or "[]", [])
    if not ids:
        return True, "本内容未引用素材库文件"
    bad = []
    for mid in ids:
        m = db.one("SELECT * FROM materials WHERE id=?", (mid,))
        if not m:
            bad.append(f"#{mid} 不存在")
            continue
        if not m["authorized"]:
            bad.append(f"{m['title'][:10]} 未授权")
        if not m["desensitized"]:
            bad.append(f"{m['title'][:10]} 未脱敏")
    if bad:
        return False, "；".join(bad[:3])
    return True, f"素材 {len(ids)} 项均已授权且脱敏"


def _norm(s: str) -> str:
    return re.sub(r"[\s，,。.!！?？：:；;、\-—|｜「」《》\"'（）()0-9a-zA-Z]", "", s or "")


def _check_homogenize(cont: dict) -> tuple[bool, str]:
    copy = db.jloads(cont.get("copy_json") or "{}", {})
    my_title = _norm(cont.get("title", ""))
    my_bodies = {pf: hashlib.md5(_norm(str(c.get("body", ""))).encode()).hexdigest() for pf, c in copy.items()}
    prev = db.q(
        "SELECT id, title, copy_json FROM contents WHERE day >= date(?, '-30 day') AND day < ? AND id<>? AND status IN ('ready','published','qc_failed')",
        (cont["day"], cont["day"], cont["id"]),
    )
    for p in prev:
        sim = difflib.SequenceMatcher(None, my_title, _norm(p["title"])).ratio()
        if sim >= 0.78:
            return False, f"与 {p['day']}《{p['title'][:14]}》标题相似度 {sim:.2f}"
        pcopy = db.jloads(p["copy_json"] or "{}", {})
        for pf, c in (pcopy or {}).items():
            h = my_bodies.get(pf)
            if h and h == hashlib.md5(_norm(str(c.get("body", ""))).encode()).hexdigest():
                return False, f"与 {p['day']} 同平台正文重复"
    return True, "近 30 天无重复"


def _check_spec(cont: dict) -> tuple[bool, str]:
    copy = db.jloads(cont.get("copy_json") or "{}", {})
    for pf, meta in cfgmod.PLATFORMS.items():
        c = copy.get(pf)
        if not c:
            return False, f"缺 {meta['name']} 文案"
        t = c.get("title", "")
        if not t:
            return False, f"{meta['name']} 标题为空"
        if len(t) > meta["title_max"]:
            return False, f"{meta['name']} 标题 {len(t)} 字，超过 {meta['title_max']}"
        if not c.get("body", "").strip():
            return False, f"{meta['name']} 正文为空"
    td = paths.workspace() / "outbox" / cont["day"] / f"c{cont['id']:04d}"
    if cont.get("type") == "card":
        cards = db.jloads(cont.get("cards_json") or "[]", [])
        if not cards:
            return False, "缺图文卡文件"
        for rel in cards:
            f = paths.workspace() / rel
            if not f.exists():
                return False, f"缺卡片文件 {Path(rel).name}"
        return True, "3 平台文案齐全；图文卡 3 张"
    v = paths.workspace() / (cont.get("video_path") or "")
    if not cont.get("video_path") or not v.exists():
        return False, "缺成片文件"
    dur = float(cont.get("duration") or 0)
    if dur < 8 or dur > 90:
        return False, f"时长 {dur:.1f}s 不在 8–90s"
    if int(cont.get("width") or 0) != 1080 or int(cont.get("height") or 0) != 1920:
        return False, f"分辨率 {cont.get('width')}x{cont.get('height')} 不是 1080x1920"
    if int(cont.get("size_kb") or 0) < 20:
        return False, "成片文件过小"
    info = engines.probe(str(v))
    if not info.get("has_audio"):
        return False, "成片无音轨（必须有配乐或旁白）"
    return True, f"3 平台文案齐全；1080×1920 / {dur:.0f}s / 含音轨"


def check(cont: dict) -> dict:
    """对单条内容执行 7 项质检。cont 为 contents 行 dict。"""
    texts = _all_texts(cont)
    runners = {
        "ai_label": lambda: _check_ai_label(cont, texts),
        "price": lambda: _check_price(texts),
        "promise": lambda: _check_promise(texts),
        "fact": lambda: _check_fact(texts),
        "desensitize": lambda: _check_desensitize(cont),
        "homogenize": lambda: _check_homogenize(cont),
        "spec": lambda: _check_spec(cont),
    }
    checks = []
    for key, name in CHECK_NAMES:
        try:
            ok, detail = runners[key]()
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"检查异常：{e}"
        checks.append({"key": key, "name": name, "ok": bool(ok), "detail": detail})
    passed = all(c["ok"] for c in checks)
    passed_n = sum(1 for c in checks if c["ok"])
    return {"passed": passed, "score": f"{passed_n}/{len(checks)}", "checks": checks}
