"""配置、口径库与红线常量。所有内部口径只存本机 workspace，不入代码库。"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from . import paths

PLATFORMS: dict[str, dict] = {
    "douyin": {
        "name": "抖音",
        "short": "抖音",
        "title_max": 30,
        "body_max": 1000,
        "publish_url": "https://creator.douyin.com/creator-micro/content/upload",
        "ai_tip": "发布页 → 作品声明 → 勾选「内容由 AI 生成」",
    },
    "shipinhao": {
        "name": "视频号",
        "short": "视频号",
        "title_max": 22,
        "body_max": 1000,
        "publish_url": "https://channels.weixin.qq.com/platform/post/create",
        "ai_tip": "发布页 → 更多设置 → 声明「AI 辅助创作」",
    },
    "xiaohongshu": {
        "name": "小红书",
        "short": "小红书",
        "title_max": 20,
        "body_max": 1000,
        "publish_url": "https://creator.xiaohongshu.com/publish/publish",
        "ai_tip": "发布页 → 更多 → 内容声明 → 勾选 AI 生成",
    },
}

# 对外价（红线：只允许出现这三个，其余价格一律拦截）
PUBLIC_PRICES = ["199", "6980", "13980"]
# 价格敏感词 / 商务口径（出现即质检拦截；具体数字由 qc 的「未授权价格数字」通用规则拦截，代码里不固化内部报价）
INTERNAL_PRICE_PATTERNS = [r"内部价", r"成本价", r"渠道价", r"返佣", r"差价", r"内部优惠", r"渠道优惠"]

# 禁用词：不承诺就业、不承诺收益、不夸大
FORBIDDEN_WORDS = [
    "包就业", "保就业", "保证就业", "包分配", "推荐就业", "安排就业", "100%就业", "百分百就业",
    "高薪就业", "学完即可接单", "保证接单", "包接单", "一定接单", "包过", "包学会", "保证学会",
    "月入过万", "月入十万", "年入百万", "稳赚", "躺赚", "保底收益", "保证收益", "轻松赚钱", "快速致富",
    "零门槛", "最权威", "第一品牌", "全网最低",
]

# 事实库：文案里出现「N 条政策 / N 部作品 / N 个板块」等数字断言时，必须与这里一致
FACTS = {"政策": 35, "作品": 46, "板块": 7}

# 初始选题库（内部，可被设置页替换；均为可公开讲述的业务内容方向，不含承诺）
TOPIC_SEED: list[dict] = [
    {"title": "AI 漫剧是怎么做出来的？一条片子从分镜到成片", "angle": "流程拆解", "biz": "招生AIGC", "score": 8.8, "source": "选题库"},
    {"title": "学 AIGC 之前，先弄清楚这 3 件事", "angle": "认知澄清", "biz": "招生AIGC", "score": 8.5, "source": "选题库"},
    {"title": "AIGC 短片《铁线虫》的镜头语言，拆给你看", "angle": "作品解析", "biz": "招生AIGC", "score": 8.2, "source": "选题库"},
    {"title": "同样用 AI，为什么有人出片快有人出片慢", "angle": "经验复盘", "biz": "招生AIGC", "score": 7.9, "source": "选题库"},
    {"title": "一条 AI 短片的生产流程，完整走一遍", "angle": "幕后纪录", "biz": "招生AIGC", "score": 7.7, "source": "选题库"},
    {"title": "零基础学 AIGC：先练手，再谈作品", "angle": "学习路径", "biz": "招生AIGC", "score": 7.4, "source": "选题库"},
    {"title": "产业园的数字沙盘，和一张效果图差在哪", "angle": "方案对比", "biz": "招商可视化", "score": 8.0, "source": "选题库"},
    {"title": "政企展厅的大屏内容，是怎么从资料变成画面的", "angle": "项目幕后", "biz": "招商可视化", "score": 7.8, "source": "选题库"},
    {"title": "招商可视化：把园区信息讲清楚的三层结构", "angle": "方法框架", "biz": "招商可视化", "score": 7.5, "source": "选题库"},
    {"title": "从航拍到沙盘：一个园区可视化项目的交付过程", "angle": "案例复盘", "biz": "招商可视化", "score": 7.2, "source": "选题库"},
    {"title": "把重复文案交给智能体之后，我们的工作流变了", "angle": "工具实践", "biz": "智能体", "score": 7.6, "source": "选题库"},
    {"title": "智能体接进业务前，先做这三步梳理", "angle": "落地方法", "biz": "智能体", "score": 7.3, "source": "选题库"},
    {"title": "基地的一天：项目交付、拍摄、剪辑同时在跑", "angle": "日常记录", "biz": "基地日常", "score": 7.0, "source": "选题库"},
    {"title": "芯小芒的新表情包，是怎么画出来的", "angle": "IP 幕后", "biz": "基地日常", "score": 6.9, "source": "选题库"},
    {"title": "用 AI 做品牌物料，哪些环节必须人来把关", "angle": "流程边界", "biz": "品牌", "score": 6.6, "source": "选题库"},
]


def _guess_material_dirs() -> list[dict]:
    root = paths.app_root()
    bases = [root.parent.parent, root.parent, root]
    specs = [
        ("视频素材/剪辑成片", "自有", "品牌", "成片,招生宣传"),
        ("视频素材/AI动漫", "自有", "招生AIGC", "AI动漫"),
        ("视频素材/短剧作品", "自有", "招生AIGC", "短剧"),
        ("品牌形象/芯小芒", "自有", "基地日常", "芯小芒,IP"),
    ]
    out = []
    for base in bases:
        cand = []
        for rel, source, biz, tags in specs:
            p = (base / rel)
            if p.exists():
                cand.append({"path": str(p).replace("\\", "/"), "source": source, "biz": biz, "tags": tags})
        if cand:
            return cand
    return []


def default_config() -> dict:
    return {
        "app_name": "创芯内容台",
        "company": "湖南创芯 · AIGC 人才与内容基地",
        "llm": {
            "enabled": False,
            "base_url": "https://api.deepseek.com/v1",
            "model": "deepseek-chat",
            "api_key": "",
            "timeout": 60,
        },
        "visual": {
            "material_policy": "auto",  # auto：本地素材优先、AI 增强；local：只用本地素材；ai：优先 AI 生成素材
            "image": {
                "enabled": False, "provider": "openai", "base_url": "https://api.openai.com/v1", "model": "gpt-image-1", "api_key": "",
                "size": "1024x1536", "path": "/images/generations", "extra_json": "", "response_path": "", "timeout": 150,
            },
            "video": {
                "enabled": False, "provider": "ark", "base_url": "https://ark.cn-beijing.volces.com/api/v3",
                "model": "doubao-seedance-1-0-pro-250528", "api_key": "",
                "access_key": "", "secret_key": "", "group_id": "", "duration": 5, "ratio": "9:16",
                "endpoint": "", "poll_endpoint": "", "request_template": "", "headers_json": "",
                "task_id_path": "id", "status_path": "status", "success_values": "succeeded,success,completed,done",
                "video_url_path": "video_url", "extra_json": "", "timeout": 600,
            },
        },
        "tts": {
            "enabled": False,
            "base_url": "https://api.openai.com/v1",
            "model": "tts-1",
            "voice": "alloy",
            "api_key": "",
            "path": "/audio/speech",
            "speed": 1.0,
        },
        "schedule": {"daily_time": "06:30", "metrics_time": "07:00", "metrics_auto": True, "poll_minutes": 30, "catch_up": True},
        "ai_guard": {
            "enabled": True,                     # 每日 AI 调用上限护栏（超限自动回退本地模板）
            "confirm_before_run": False,         # 生成前确认：开启后自动任务不调用 AI，手动运行会先提示
            "daily_llm": 60,                     # 大模型调用次数 / 天
            "daily_image": 40,                   # AI 配图张数 / 天
            "daily_video": 6,                    # AI 视频条数 / 天
            "daily_tts": 60,                     # 旁白配音句数 / 天
        },
        "update": {
            "auto": True,
            "poll_minutes": 5,
            "source_dir": "",
            "apply_on_idle": True,
            "github_check": True,                                   # 在线检查 GitHub Releases（公开仓库，自动更新）
            "github_repo": "manchuyi0319/chuangxin-content-studio", # owner/repo
        },
        "desktop": {"autostart": False, "close_to_tray": True, "create_shortcut": True},
        "publish": {"daily_count": 3},
        "material_dirs": _guess_material_dirs(),
        "engines": {"ffmpeg": "", "autoclip": "", "mpt": "", "maitian": "", "node": ""},
        "copy": {
            "brand_sign": "湖南创芯",
            "cta": "想了解课程和项目，评论或私信「了解」。",
            "ai_label": "AI 生成",
        },
    }


def _deep_merge(base: dict, patch: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (patch or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config() -> dict:
    p: Path = paths.config_path()
    cfg = default_config()
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            cfg = _deep_merge(cfg, data)
        except Exception:
            pass
    # 老配置补全：如果素材目录为空且能自动发现，补一次
    if not cfg.get("material_dirs"):
        cfg["material_dirs"] = _guess_material_dirs()
    _migrate_visual(cfg)
    return cfg


def _migrate_visual(cfg: dict) -> None:
    """兼容 v0.3 之前的扁平 visual 配置：把顶层 key 并入 visual.image。"""
    vis = cfg.get("visual")
    if not isinstance(vis, dict):
        return
    if not isinstance(vis.get("image"), dict):
        vis["image"] = {}
    img = vis["image"]
    legacy_keys = ("enabled", "base_url", "model", "api_key", "size", "timeout")
    if any(k in vis for k in ("base_url", "api_key", "model")):
        if not img.get("base_url") and vis.get("base_url"):
            img["base_url"] = vis.get("base_url")
        if not img.get("model") and vis.get("model"):
            img["model"] = vis.get("model")
        if not img.get("api_key") and vis.get("api_key"):
            img["api_key"] = vis.get("api_key")
        if vis.get("size"):
            img["size"] = vis.get("size")
        if vis.get("enabled") and img.get("enabled") is False:
            img["enabled"] = True
        img.setdefault("provider", "openai")
        img.setdefault("path", "/images/generations")
    for k in legacy_keys:
        vis.pop(k, None)
    if vis.get("material_policy") not in ("auto", "local", "ai"):
        vis["material_policy"] = "auto"
    if not isinstance(vis.get("video"), dict):
        vis["video"] = {}
    if not isinstance(cfg.get("tts"), dict):
        cfg["tts"] = {}
    sch = cfg.setdefault("schedule", {})
    sch.setdefault("metrics_time", "07:00")
    sch.setdefault("metrics_auto", True)
    g = cfg.setdefault("ai_guard", {})
    if not isinstance(g, dict):
        cfg["ai_guard"] = {}
        g = cfg["ai_guard"]
    g.setdefault("enabled", True)
    g.setdefault("confirm_before_run", False)
    for k, dv in (("daily_llm", 60), ("daily_image", 40), ("daily_video", 6), ("daily_tts", 60)):
        g.setdefault(k, dv)
    up = cfg.setdefault("update", {})
    if not isinstance(up, dict):
        cfg["update"] = {}
        up = cfg["update"]
    up.setdefault("github_check", True)
    up.setdefault("github_repo", "manchuyi0319/chuangxin-content-studio")
    dk = cfg.setdefault("desktop", {})
    if not isinstance(dk, dict):
        cfg["desktop"] = {}
        dk = cfg["desktop"]
    dk.setdefault("create_shortcut", True)
    cfg.setdefault("engines", {}).setdefault("node", "")


def save_config(cfg: dict) -> None:
    p: Path = paths.config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def merge_and_save(patch: dict) -> dict:
    cfg = _deep_merge(load_config(), patch)
    save_config(cfg)
    return cfg
