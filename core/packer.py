"""发布包装配：每条内容一个目录，含视频/图文卡/文案/核对清单/发布包.md。"""
from __future__ import annotations

import json
from pathlib import Path

from . import config as cfgmod
from . import db, paths

TYPE_NAMES = {"clip": "真实素材切片", "theme": "主题成片", "card": "小红书图文卡"}


def pack_dir(day: str, cid: int) -> Path:
    d = paths.workspace() / "outbox" / day / f"c{cid:04d}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _platform_md(name: str, c: dict, meta: dict) -> str:
    return "\n".join(
        [
            f"### {name}",
            f"**标题**（≤{meta['title_max']} 字）：{c.get('title', '')}",
            "",
            "**正文**：",
            "",
            "```",
            c.get("body", ""),
            "```",
            "",
            f"**话题**：{c.get('hashtags', '')}",
            f"**首评**：{c.get('first_comment', '')}",
            f"**发布页**：{meta['publish_url']}",
            f"**AI 声明**：{meta['ai_tip']}",
            "",
        ]
    )


def build(cont: dict) -> dict:
    """把内容装配成发布包写入 outbox，返回关键路径。"""
    cid, day = cont["id"], cont["day"]
    d = pack_dir(day, cid)
    copy = db.jloads(cont.get("copy_json") or "{}", {})
    qc = db.jloads(cont.get("qc_json") or "{}", {})
    cards = db.jloads(cont.get("cards_json") or "[]", [])
    type_name = TYPE_NAMES.get(cont.get("type", "theme"), "内容")

    (d / "copy.json").write_text(json.dumps(copy, ensure_ascii=False, indent=2), encoding="utf-8")

    media_lines = []
    if cont.get("video_path"):
        media_lines.append(f"- 成片：`{Path(cont['video_path']).name}`（1080×1920，{cont.get('duration', 0):.0f}s）")
    if cards:
        media_lines.append(f"- 图文卡：{len(cards)} 张（1080×1440，`cards/`）")
    if cont.get("cover_path"):
        media_lines.append(f"- 封面：`{Path(cont['cover_path']).name}`")
    if (d / "subtitles.srt").exists():
        media_lines.append("- 字幕：`subtitles.srt`（SRT，画面与旁白逐句对齐）")
    if cont.get("source_note"):
        media_lines.append(f"- 素材：{cont['source_note']}")

    qc_lines = [f"- {'✅' if c['ok'] else '❌'} {c['name']}：{c['detail']}" for c in qc.get("checks", [])]

    md = [
        f"# 发布包 · {day} · c{cid:04d}",
        "",
        f"**标题**：{cont.get('title', '')}",
        f"**类型**：{type_name} ｜ **业务线**：{cont.get('biz', '')} ｜ **质检**：{qc.get('score', '-')} 通过",
        "",
        "## 素材文件",
        *media_lines,
        f"- AI 声明：{cont.get('ai_notice', '')}",
        "",
        "## 各平台文案（复制粘贴）",
        "",
    ]
    for pf in ("douyin", "shipinhao", "xiaohongshu"):
        if pf in copy:
            md.append(_platform_md(cfgmod.PLATFORMS[pf]["name"], copy[pf], cfgmod.PLATFORMS[pf]))
    md += [
        "## 质检记录",
        *qc_lines,
        "",
        "## 发布前核对",
        "- [ ] 成片/图文卡已导出到本机",
        "- [ ] 标题、正文、话题、首评均已复制到平台发布页",
        "- [ ] 已在发布页勾选 AI 生成 / AI 辅助创作声明",
        "- [ ] 发布完成后回到「创芯内容台 → 今日发布」点「已发布 ✓」",
        "",
    ]
    (d / "发布包.md").write_text("\n".join(md), encoding="utf-8")
    checklist = "\n".join(
        [
            "# 发布前核对清单",
            "",
            "- [ ] 已导出视频 / 图文卡到本机",
            "- [ ] 已复制标题、正文、话题、首评",
            "- [ ] 已在平台发布页添加 AI 声明",
            "- [ ] 已手动发布到目标平台",
            "- [ ] 已回应用台点击「已发布 ✓」",
            "",
            "质检结论：" + qc.get("score", "-") + ("（通过）" if qc.get("passed") else "（未通过，禁止发布）"),
            "",
        ]
    )
    (d / "checklist.md").write_text(checklist, encoding="utf-8")
    return {"dir": str(d), "pack_md": str(d / "发布包.md"), "checklist": str(d / "checklist.md")}


def write_weekly(day: str, data: dict) -> Path:
    out_dir = paths.workspace() / "exports"
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"周报_{day}.md"
    lines = [
        f"# 自媒体周报 · {day}",
        "",
        f"- 本周产出：{data.get('produced', 0)} 条；已发布：{data.get('published', 0)} 条",
        f"- 播放：{data.get('plays', 0)}；点赞：{data.get('likes', 0)}；评论：{data.get('comments', 0)}；收藏：{data.get('saves', 0)}；线索：{data.get('leads', 0)}",
        "",
        "## 内容明细",
        "",
        "| 日期 | 内容 | 平台 | 播放 | 点赞 | 评论 | 线索 |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for r in data.get("rows", []):
        lines.append(
            f"| {r.get('day', '')} | {r.get('title', '')[:18]} | {r.get('platform', '')} | {r.get('plays', 0)} | {r.get('likes', 0)} | {r.get('comments', 0)} | {r.get('leads', 0)} |"
        )
    if not data.get("rows"):
        lines.append("| - | 暂无数据 | - | 0 | 0 | 0 | 0 |")
    biz_rows = data.get("biz_rows") or []
    lines += ["", "## 业务线表现（近 7 天）", "", "| 业务线 | 内容数 | 播放 | 均播 | 点赞 | 线索 |", "|---|---:|---:|---:|---:|---:|"]
    for r in biz_rows:
        lines.append(
            f"| {r.get('biz', '')} | {r.get('n', 0)} | {r.get('plays', 0)} | {r.get('avg_plays', 0)} | {r.get('likes', 0)} | {r.get('leads', 0)} |"
        )
    if not biz_rows:
        lines.append("| - | 暂无回流数据 | - | - | - | - |")
    for a in data.get("advice") or []:
        lines.append(f"- {a}")
    lines += ["", "> 数据来自 workspaces/data/ops.sqlite 的 metrics 表（麦田只读采集或 CSV 导入）。", ""]
    p.write_text("\n".join(lines), encoding="utf-8")
    return p
