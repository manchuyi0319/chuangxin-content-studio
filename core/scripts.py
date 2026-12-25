"""脚本与各平台文案生成：本地模板兜底 + 可选 LLM 改写。"""
from __future__ import annotations

import re

from . import config, llm

KIT: dict[str, dict] = {
    "招生AIGC": {
        "hook": "很多人问，学 AIGC 到底在学什么？今天用一条内容讲清楚。",
        "points": [
            "先学流程：选题、分镜、生成、剪辑，每一步都有对应工具",
            "再练判断：镜头、节奏、声音，决定成片能不能看",
            "最后攒作品：拿得出手的片子，比空口说更有说服力",
        ],
        "cta": "想了解课程安排，评论区或私信「了解」。",
        "tags": ["#AIGC", "#AI短片", "#AI动漫", "#湖南创芯", "#内容创作"],
    },
    "招商可视化": {
        "hook": "一张效果图和一个能用的数字沙盘，差别到底在哪？拆开讲。",
        "points": [
            "信息层：园区有什么、在哪、什么进度，一屏能看清",
            "空间层：航拍、建模、实景叠合，让人有真实方位感",
            "表达层：讲解节奏跟着镜头走，汇报时不用来回翻页",
        ],
        "cta": "需要了解可视化项目合作，私信「项目」。",
        "tags": ["#招商可视化", "#数字沙盘", "#园区展厅", "#大屏可视化", "#湖南创芯"],
    },
    "智能体": {
        "hook": "把重复的文案和数据整理交给智能体，我们是这样落地的。",
        "points": [
            "先拆流程：哪些步骤固定、哪些必须人来判断",
            "再接数据：把资料库和工具接进来，让输出有依据",
            "最后设卡点：关键内容加审核，避免它自由发挥",
        ],
        "cta": "想聊智能体落地场景，私信「智能体」。",
        "tags": ["#AI智能体", "#工作流", "#提效工具", "#AIGC", "#湖南创芯"],
    },
    "基地日常": {
        "hook": "基地的一天，拍摄、剪辑、项目交付同时在跑。",
        "points": [
            "上午：对接需求、定分镜，把要讲的事说清楚",
            "下午：生成、剪辑、调色，一条片子反复打磨",
            "晚上：复盘数据，看下一条怎么做得更好",
        ],
        "cta": "想来看现场或了解基地，评论区留言。",
        "tags": ["#基地日常", "#AIGC", "#内容创作", "#幕后记录", "#湖南创芯"],
    },
    "品牌": {
        "hook": "用 AI 做品牌物料，哪些环节一定要人来把关？",
        "points": [
            "品牌调性：颜色、字体、语气，不能让模型随意发挥",
            "事实口径：数字和说法必须对得上，不能编",
            "最后审看：出街前逐条检查，避免返工和风险",
        ],
        "cta": "想了解我们的内容合作方式，私信「了解」。",
        "tags": ["#品牌设计", "#AIGC", "#内容运营", "#创作流程", "#湖南创芯"],
    },
}

SUFFIX = ["", "｜实操拆解", "｜幕后记录"]


def _fit_title(text: str, max_len: int) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= max_len:
        return text
    parts = re.split(r"[，,：:？?！!。]", text)
    out = ""
    for p in parts:
        p = p.strip()
        if not p:
            continue
        cand = (out + "，" + p) if out else p
        if len(cand) <= max_len:
            out = cand
        else:
            break
    if out and len(out) >= 4:
        return out
    return text[: max_len - 1].rstrip("，,：: ") + "…"


def _hashtags(tags: list[str], platform: str) -> str:
    if platform == "douyin":
        return " ".join(tags[:4])
    if platform == "shipinhao":
        return " ".join(tags[:3])
    return " ".join(tags[:6])


def build(topic: dict, cfg: dict | None = None, variant: int = 0) -> dict:
    """根据选题生成一套文案：三平台标题/正文/话题/首评 + 脚本 + 封面字。"""
    cfg = cfg or config.load_config()
    biz = topic.get("biz") or "品牌"
    kit = KIT.get(biz, KIT["品牌"])
    title_raw = topic.get("title") or "今天聊一个内容制作问题"
    hook = kit["hook"] if variant == 0 else f"{kit['hook']}（第 {variant + 1} 个角度）"
    points = kit["points"]
    ai_notice = cfg.get("copy", {}).get("ai_notice") or "本内容含 AI 生成内容，已按平台要求添加 AI 生成标识。"
    cta = cfg.get("copy", {}).get("cta") or kit["cta"]

    copy: dict[str, dict] = {}
    # 抖音
    t = _fit_title(title_raw, config.PLATFORMS["douyin"]["title_max"])
    if variant > 0:
        suf = SUFFIX[variant % len(SUFFIX)]
        base = _fit_title(title_raw, config.PLATFORMS["douyin"]["title_max"] - len(suf))
        t = base + suf
    body_dy = "\n".join(
        [
            title_raw,
            "",
            hook,
            "",
            f"① {points[0]}",
            f"② {points[1]}",
            f"③ {points[2]}",
            "",
            f"{cta}",
            f"（{ai_notice}）",
        ]
    )
    copy["douyin"] = {
        "title": t,
        "body": body_dy,
        "hashtags": _hashtags(kit["tags"], "douyin"),
        "first_comment": f"{topic.get('angle') or '拆解'}这条内容，你更想先看哪一步？",
    }
    # 视频号
    t2 = _fit_title(title_raw, config.PLATFORMS["shipinhao"]["title_max"])
    if variant > 0:
        t2 = _fit_title(t2, max(8, config.PLATFORMS["shipinhao"]["title_max"] - 3)) + "（新版）"
    body_wx = "\n".join(
        [
            f"{hook}",
            f"第一，{points[0]}。",
            f"第二，{points[1]}。",
            f"第三，{points[2]}。",
            f"{cta}",
            ai_notice,
        ]
    )
    copy["shipinhao"] = {
        "title": t2,
        "body": body_wx,
        "hashtags": _hashtags(kit["tags"], "shipinhao"),
        "first_comment": "有具体想看的方向，可以留言，我们按选题拍。",
    }
    # 小红书
    t3 = _fit_title(title_raw, config.PLATFORMS["xiaohongshu"]["title_max"])
    if variant > 0:
        t3 = _fit_title(t3, max(6, config.PLATFORMS["xiaohongshu"]["title_max"] - 3)) + "｜新版"
    body_xhs = "\n".join(
        [
            f"{title_raw}",
            "",
            f"一句话先说结论：{hook}",
            "",
            f"1️⃣ {points[0]}",
            f"2️⃣ {points[1]}",
            f"3️⃣ {points[2]}",
            "",
            f"{cta}",
            ai_notice,
        ]
    )
    copy["xiaohongshu"] = {
        "title": t3,
        "body": body_xhs,
        "hashtags": _hashtags(kit["tags"], "xiaohongshu"),
        "first_comment": "需要完整流程清单的，评论区留「流程」。",
    }

    # 可选：LLM 润色（失败不影响兜底文案）
    if cfg.get("llm", {}).get("enabled") and cfg.get("llm", {}).get("api_key"):
        refined = _llm_refine(cfg, topic, copy, ai_notice)
        if refined:
            copy = refined

    cover_text = _fit_title(topic.get("title", ""), 12)
    script = "\n".join(
        [
            "【镜头脚本】",
            "0–3s 钩子：" + hook,
            "3–12s 要点①：" + points[0],
            "12–22s 要点②：" + points[1],
            "22–30s 要点③：" + points[2],
            "30–35s 收尾：" + cta,
            "【屏幕角标】AI 生成 · 仅作内容演示",
        ]
    )
    return {
        "title": title_raw,
        "cover_text": cover_text,
        "ai_notice": ai_notice,
        "copy": copy,
        "script": script,
    }


def _llm_refine(cfg: dict, topic: dict, copy: dict, ai_notice: str) -> dict | None:
    prompt = (
        f"业务线：{topic.get('biz')}；选题：{topic.get('title')}；角度：{topic.get('angle')}\n"
        "请改写三个平台的文案，保持事实克制，不承诺就业/收益，不出现任何价格数字，不出现英文缩写以外的夸大词。"
        "每平台标题不得超过各自限制：抖音30字、视频号22字、小红书20字。保留 AI 生成声明。\n"
        '只返回 JSON：{"douyin":{"title":"","body":"","hashtags":"","first_comment":""},"shipinhao":{...},"xiaohongshu":{...}}\n'
        "参考草稿：" + str(copy)
    )
    data = llm.chat_json(cfg, "你是严谨的中文短视频运营编辑，输出严格 JSON。", prompt)
    if not isinstance(data, dict):
        return None
    out = {}
    for k in ("douyin", "shipinhao", "xiaohongshu"):
        src = data.get(k)
        if not isinstance(src, dict):
            return None
        title = _fit_title(str(src.get("title") or copy[k]["title"]), config.PLATFORMS[k]["title_max"])
        body = str(src.get("body") or copy[k]["body"])
        if "AI" not in body:
            body = body + "\n" + ai_notice
        out[k] = {
            "title": title,
            "body": body,
            "hashtags": str(src.get("hashtags") or copy[k]["hashtags"]),
            "first_comment": str(src.get("first_comment") or copy[k]["first_comment"]),
        }
    return out
