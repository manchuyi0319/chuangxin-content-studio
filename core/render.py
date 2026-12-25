"""渲染引擎：三条线（切片 / 主题成片 / 图文卡）与统一后处理（水印、AI 标识、竖屏规格）。

- 切片：若 AutoClip 环境就绪则调用其 CLI，否则用内置 FFmpeg 切片（同一套后处理）。
- 主题成片：若 MoneyPrinterTurbo 就绪则调用其 CLI，否则用内置品牌图卡成片。
- 图文卡：Pillow 直接出图（1080×1440）。
"""
from __future__ import annotations

import copy
import hashlib
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import config as cfgmod
from . import db, engines, materials, paths

W, H = 1080, 1920
CW, CH = 1080, 1440
BLUE = (0, 114, 206)
BLUE_D = (0, 74, 148)
ORANGE = (247, 148, 29)
NAVY = (13, 27, 46)
INK = (17, 25, 40)
MUTED = (100, 116, 139)
BG_LIGHT = (246, 249, 254)
WHITE = (255, 255, 255)

ASSETS = paths.resource("app", "web", "assets")


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    for name in (("msyhbd.ttc", "msyh.ttc", "simhei.ttf") if bold else ("msyh.ttc", "simhei.ttf")):
        p = Path("C:/Windows/Fonts") / name
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                continue
    return ImageFont.load_default()


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    no_start = set("？?！!。，,、；;：:）)】》」』”’…")
    lines: list[str] = []
    for raw in str(text).split("\n"):
        cur = ""
        for token in re.findall(r"[A-Za-z0-9]+|\s+|.", raw):
            if token == "\n":
                continue
            if token in no_start and cur and draw.textlength(cur + token, font=font) <= max_w * 1.08:
                cur += token
                continue
            if draw.textlength(cur + token, font=font) <= max_w:
                cur += token
            else:
                if cur.strip():
                    lines.append(cur.rstrip())
                cur = token.lstrip() if token.isspace() else token
        lines.append(cur.rstrip())
    return lines or [""]


def _vgrad(w: int, h: int, c1: tuple, c2: tuple) -> Image.Image:
    strip = Image.new("RGB", (1, h))
    px = strip.load()
    for y in range(h):
        t = y / max(1, h - 1)
        px[0, y] = tuple(int(c1[i] * (1 - t) + c2[i] * t) for i in range(3))
    return strip.resize((w, h)).convert("RGBA")


def _paste_logo_mark(img: Image.Image, xy: tuple[int, int], height: int) -> int:
    p = ASSETS / "logo_mark.png"
    if not p.exists():
        return 0
    logo = Image.open(p).convert("RGBA")
    w = int(logo.width * height / logo.height)
    logo = logo.resize((w, height), Image.LANCZOS)
    img.alpha_composite(logo, (int(xy[0]), int(xy[1])))
    return w


def _paste_logo_full(img: Image.Image, xy: tuple[int, int], height: int) -> int:
    p = ASSETS / "logo.png"
    if not p.exists():
        return 0
    logo = Image.open(p).convert("RGBA")
    w = int(logo.width * height / logo.height)
    logo = logo.resize((w, height), Image.LANCZOS)
    img.alpha_composite(logo, (int(xy[0]), int(xy[1])))
    return w



def _paste_logo_pill(img: Image.Image, xy: tuple[int, int], height: int) -> int:
    """深色背景用：白底圆角胶囊 + 完整 logo（保证蓝色字可读）。"""
    p = ASSETS / "logo.png"
    if not p.exists():
        return 0
    logo = Image.open(p).convert("RGBA")
    w = int(logo.width * height / logo.height)
    logo = logo.resize((w, height), Image.LANCZOS)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y = int(xy[0]), int(xy[1])
    d.rounded_rectangle((x - 18, y - 11, x + w + 18, y + height + 11), radius=(height + 22) // 2, fill=(255, 255, 255, 238))
    img.alpha_composite(layer)
    img.alpha_composite(logo, (x, y))
    return w


def _draw_ai_badge(img: Image.Image, right: int = 48, top: int = 74, size: int = 30, dark: bool = True) -> None:
    """显式 AI 标识角标：右上角，深色底 + 橙点 + 「AI 生成」。"""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = _font(size, True)
    text = "AI 生成"
    tw = int(d.textlength(text, font=f))
    pad_x, pad_y = 26, 16
    bw, bh = tw + pad_x * 2 + 26, size + pad_y * 2
    x0, y0 = right - bw, top
    fill = (10, 18, 32, 190) if dark else (255, 255, 255, 230)
    fg = (255, 255, 255, 255) if dark else INK + (255,)
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), radius=bh // 2, fill=fill)
    d.ellipse((x0 + 20, y0 + bh // 2 - 6, x0 + 32, y0 + bh // 2 + 6), fill=ORANGE + (255,))
    d.text((x0 + 44, y0 + (bh - size) / 2 - 4), text, font=f, fill=fg)
    img.alpha_composite(layer)


def _footer(img: Image.Image, left_text: str = "湖南创芯 · AIGC 人才与内容基地", dark: bool = True) -> None:
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = _font(26, False)
    color = (220, 232, 246, 230) if dark else (100, 116, 139, 255)
    d.text((48, img.height - 62), left_text, font=f, fill=color)
    img.alpha_composite(layer)


# ------------------------------ 叠加层（视频统一后处理） ------------------------------

def make_overlay(content: dict, out_png: Path) -> Path:
    """1080×1920 透明 PNG：品牌胶囊 + 标题卡 + AI 标识 + 声明。"""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # 顶部左侧品牌胶囊
    pill = (48, 60, 48 + 330, 60 + 104)
    d.rounded_rectangle(pill, radius=28, fill=(255, 255, 255, 238))
    _paste_logo_mark(img, (68, 76), 72)
    d = ImageDraw.Draw(img)
    d.text((158, 78), "湖南创芯", font=_font(30, True), fill=NAVY + (255,))
    d.text((158, 118), "AIGC 内容基地", font=_font(20, False), fill=MUTED + (255,))

    # 右上 AI 标识
    _draw_ai_badge(img, right=W - 48, top=74, size=30, dark=True)

    # 底部标题卡
    title = content.get("cover_text") or content.get("title") or ""
    ai_notice = content.get("ai_notice") or "本内容含 AI 生成内容，已按平台要求添加标识。"
    card_top = 1310
    d.rounded_rectangle((48, card_top, W - 48, H - 56), radius=40, fill=(9, 17, 30, 208))
    d.rounded_rectangle((84, card_top + 34, 84 + 84, card_top + 42), radius=4, fill=ORANGE + (255,))
    f_title = _font(58, True)
    lines = _wrap(d, title, f_title, W - 190)[:3]
    y = card_top + 70
    for ln in lines:
        d.text((84, y), ln, font=f_title, fill=WHITE + (255,))
        y += 82
    f_sub = _font(26, False)
    sub_lines = _wrap(d, ai_notice, f_sub, W - 190)[:2]
    sy = H - 56 - 34 - len(sub_lines) * 38
    for ln in sub_lines:
        d.text((84, sy), ln, font=f_sub, fill=(198, 214, 234, 235))
        sy += 38
    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    return out_png


CLIP_BAND = 132  # 素材切片顶部品牌条高度；这条以内只放品牌与 AI 标识，下方原片区域零叠加


def make_clip_overlay(content: dict, out_png: Path) -> Path:
    """真实素材切片专用叠加层：只在顶部品牌条放 logo / 品牌名 / AI 标识，原片区域完全透明。

    原片自带的硬字幕（多在底部 70%–80%）、台标（常在四角）与水印（右下）全部原样保留，不可被遮挡。
    """
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # 顶部品牌条：深藏青 → 品牌蓝的横向渐变 + 橙色细线收边
    band = Image.new("RGBA", (W, CLIP_BAND), (0, 0, 0, 0))
    bd = ImageDraw.Draw(band)
    for x in range(W):
        t = x / (W - 1)
        bd.line([(x, 0), (x, CLIP_BAND - 4)], fill=(int(9 - 6 * t), int(22 + 34 * t), int(42 + 78 * t), 255))
    bd.rectangle((0, 0, 132, 4), fill=ORANGE + (255,))
    bd.rectangle((0, CLIP_BAND - 4, W, CLIP_BAND), fill=(255, 255, 255, 52))
    img.alpha_composite(band)

    # 左侧：白底小胶囊 + logo + 品牌名（整体贴条带下半部，顶部 48px 留给手机状态栏）
    d = ImageDraw.Draw(img)
    cy = 94
    d.rounded_rectangle((40, cy - 30, 104, cy + 30), radius=30, fill=(255, 255, 255, 244))
    _paste_logo_mark(img, (52, cy - 20), 40)
    d = ImageDraw.Draw(img)
    d.text((118, cy - 27), "湖南创芯", font=_font(29, True), fill=WHITE + (255,))
    d.text((119, cy + 8), "AIGC 内容基地", font=_font(18, False), fill=(196, 214, 236, 240))

    # 右侧：AI 标识（法规要求，常显且清晰）
    f_ai = _font(25, True)
    text = "AI 生成"
    tw = int(d.textlength(text, font=f_ai))
    bw, bh = tw + 46 + 24, 52
    x0, y0 = W - 40 - bw, cy - bh // 2
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), radius=bh // 2, fill=(255, 255, 255, 30), outline=(255, 255, 255, 78), width=2)
    d.ellipse((x0 + 20, cy - 6, x0 + 32, cy + 6), fill=ORANGE + (255,))
    d.text((x0 + 46, cy - 17), text, font=f_ai, fill=WHITE + (255,))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    return out_png


# ------------------------------ 视觉风格与模板（4 套，按内容轮换） ------------------------------

STYLES = [
    {
        "key": "ocean", "name": "深海蓝",
        "grad": ((9, 24, 48), (0, 74, 150)),
        "accent": ORANGE, "accent_ink": (20, 24, 32),
        "band": ((9, 24, 48), (0, 84, 166)),
        "soft": (246, 249, 254), "ink": INK, "muted": MUTED,
        "deco": ((255, 255, 255, 16), (247, 148, 29, 34), (0, 114, 206, 90)),
    },
    {
        "key": "aurora", "name": "极光青",
        "grad": ((4, 32, 38), (10, 108, 116)),
        "accent": (255, 196, 84), "accent_ink": (18, 28, 30),
        "band": ((4, 32, 38), (12, 116, 124)),
        "soft": (242, 250, 250), "ink": INK, "muted": (94, 114, 116),
        "deco": ((255, 255, 255, 18), (255, 196, 84, 44), (0, 180, 180, 80)),
    },
    {
        "key": "violet", "name": "暮光紫",
        "grad": ((26, 15, 52), (88, 48, 152)),
        "accent": (255, 178, 72), "accent_ink": (26, 18, 10),
        "band": ((26, 15, 52), (98, 56, 170)),
        "soft": (248, 246, 255), "ink": INK, "muted": (104, 98, 132),
        "deco": ((255, 255, 255, 16), (255, 178, 72, 40), (140, 100, 255, 80)),
    },
    {
        "key": "sunrise", "name": "晨曦橙",
        "grad": ((44, 20, 12), (182, 78, 16)),
        "accent": (255, 214, 130), "accent_ink": (44, 24, 8),
        "band": ((44, 20, 12), (198, 88, 18)),
        "soft": (255, 249, 243), "ink": INK, "muted": (120, 102, 92),
        "deco": ((255, 255, 255, 18), (255, 214, 130, 40), (255, 120, 40, 80)),
    },
]


def _pick_style(content: dict) -> tuple[dict, int]:
    """同一内容固定同一风格；同一天 3 条按 slot 保证配色不重复，跨天自动换色，排版按内容轮换。"""
    day = str(content.get("day", ""))
    dh = int(hashlib.md5(day.encode("utf-8")).hexdigest()[:8], 16)
    slot = content.get("slot")
    if slot is None:
        slot = int(content.get("id", 0) or 0)
    st = STYLES[(dh + int(slot)) % len(STYLES)]
    vh = int(hashlib.md5(f"{day}-{content.get('id', 0)}-{content.get('biz', '')}".encode("utf-8")).hexdigest()[:8], 16)
    return st, vh % 4


def style_name(content: dict) -> str:
    return _pick_style(content)[0]["name"]


def _ctext(d: ImageDraw.ImageDraw, cx: int, y: int, text: str, font, fill) -> None:
    w = int(d.textlength(text, font=font))
    d.text((cx - w // 2, y), text, font=font, fill=fill)


def _scrim(w: int, h: int, top_a: int = 96, bot_a: int = 214) -> Image.Image:
    """AI 配图上的可读性蒙版：上浅下深的藏青渐变。"""
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = layer.load()
    for y in range(h):
        t = y / max(1, h - 1)
        a = int(top_a + (bot_a - top_a) * (t ** 0.82))
        for x in range(0, w, 4):
            for k in range(min(4, w - x)):
                px[x + k, y] = (6, 16, 32, a)
    return layer


def _bg(w: int, h: int, st: dict, variant: int) -> Image.Image:
    img = _vgrad(w, h, st["grad"][0], st["grad"][1])
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d1, d2, d3 = st["deco"]
    if variant == 0:
        d.ellipse((int(w * 0.57), int(-h * 0.07), int(w * 1.13), int(h * 0.24)), fill=d1)
        d.ellipse((int(-w * 0.24), int(h * 0.65), int(w * 0.35), int(h * 0.985)), fill=d2)
        d.ellipse((int(w * 0.70), int(h * 0.755), int(w * 1.04), int(h * 0.943)), fill=d3)
    elif variant == 1:
        r = int(w * 0.60)
        cx, cy = int(w * 0.94), int(h * 0.10)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=d1, width=max(26, w // 32))
        r2 = int(w * 0.44)
        d.ellipse((cx - r2, cy - r2, cx + r2, cy + r2), outline=d2, width=max(10, w // 90))
        d.ellipse((int(-w * 0.18), int(h * 0.74), int(w * 0.30), int(h * 0.99)), fill=d2)
        d.ellipse((int(w * 0.82), int(h * 0.86), int(w * 0.90), int(h * 0.92)), fill=d3)
    elif variant == 2:
        d.polygon([(w * 0.56, 0), (w, 0), (w, h * 0.30)], fill=d1)
        d.ellipse((int(-w * 0.22), int(h * 0.62), int(w * 0.32), int(h * 0.96)), fill=d2)
        r = int(w * 0.50)
        cx, cy = int(w * 0.88), int(h * 0.82)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=d3, width=max(14, w // 70))
    else:
        d.ellipse((int(w * 0.52), int(h * 0.06), int(w * 1.06), int(h * 0.44)), fill=d1)
        d.ellipse((int(-w * 0.16), int(h * 0.70), int(w * 0.34), int(h * 0.99)), fill=d2)
        d.polygon([(0, 0), (w * 0.34, 0), (0, h * 0.22)], fill=d3)
    img.alpha_composite(layer)
    return img


def _fit_title(d: ImageDraw.ImageDraw, title: str, max_w: int, max_lines: int, start_size: int, min_size: int = 58):
    """标题自适应：缩小字号直到行数不超限且末行不出现单字孤行。"""
    size = start_size
    while size >= min_size:
        f = _font(size, True)
        lines = _wrap(d, title, f, max_w)
        orphan = len(lines) > 1 and len(lines[-1].strip()) <= 1
        if len(lines) <= max_lines and not orphan:
            return f, lines, size
        size -= 4
    f = _font(min_size, True)
    return f, _wrap(d, title, f, max_w)[:max_lines], min_size


def _draw_cover(img: Image.Image, st: dict, variant: int, tag: str, title: str, sub: str, title_size: int) -> None:
    """封面版式：4 种变体（左上 / 居中 / 底部大字 / 白卡面板）。"""
    w, h = img.size
    accent, aink = st["accent"], st["accent_ink"]
    _paste_logo_pill(img, (int(w * 0.06), int(w * 0.068)), 54)
    d = ImageDraw.Draw(img)
    f_tag = _font(30, True)
    tag_w = int(d.textlength(tag, font=f_tag)) + 48
    sub_col = (225, 236, 250, 235)

    if variant == 0:
        x, y = 58, int(h * 0.235)
        d.rounded_rectangle((x, y, x + tag_w, y + 60), radius=30, fill=accent + (255,))
        d.text((x + 22, y + 10), tag, font=f_tag, fill=aink + (255,))
        f_big, lines, ts = _fit_title(d, title, w - 130, 4, title_size)
        ty = y + 130
        for ln in lines:
            d.text((x - 4, ty), ln, font=f_big, fill=WHITE + (255,))
            ty += int(ts * 1.26)
        d.text((x, ty + 24), sub, font=_font(36, False), fill=sub_col)
        d.rectangle((x, h - int(h * 0.095), x + 120, h - int(h * 0.090)), fill=accent + (255,))
    elif variant == 1:
        f_big, lines, ts = _fit_title(d, title, w - 180, 4, title_size + 2)
        ty = int(h * 0.29)
        d.rounded_rectangle(((w - tag_w) // 2, ty - 112, (w + tag_w) // 2, ty - 52), radius=30, fill=accent + (255,))
        _ctext(d, w // 2, ty - 102, tag, f_tag, aink + (255,))
        for ln in lines:
            _ctext(d, w // 2, ty, ln, f_big, WHITE + (255,))
            ty += int(ts * 1.26)
        d.rounded_rectangle(((w - 140) // 2, ty + 26, (w + 140) // 2, ty + 34), radius=4, fill=accent + (255,))
        _ctext(d, w // 2, ty + 70, sub, _font(36, False), sub_col)
    elif variant == 2:
        f_big, lines, ts = _fit_title(d, title, w - 130, 4, title_size + 4)
        total = len(lines) * int(ts * 1.24)
        ty = h - int(h * 0.215) - total
        x = 58
        d.rounded_rectangle((x, ty - 106, x + tag_w, ty - 46), radius=30, fill=accent + (255,))
        d.text((x + 22, ty - 96), tag, font=f_tag, fill=aink + (255,))
        for ln in lines:
            d.text((x - 4, ty), ln, font=f_big, fill=WHITE + (255,))
            ty += int(ts * 1.24)
        d.text((x, ty + 20), sub, font=_font(36, False), fill=sub_col)
        # 右上装饰竖条
        d.rounded_rectangle((w - 196, int(h * 0.21), w - 184, int(h * 0.21) + 240), radius=6, fill=accent + (255,))
        d.rounded_rectangle((w - 154, int(h * 0.21) + 70, w - 142, int(h * 0.21) + 240), radius=6, fill=(255, 255, 255, 84))
    else:
        px0, px1 = 54, w - 54
        py0, py1 = int(h * 0.21), int(h * 0.80)
        panel = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        pd = ImageDraw.Draw(panel)
        pd.rounded_rectangle((px0, py0, px1, py1), radius=44, fill=(255, 255, 255, 246))
        pd.rounded_rectangle((px0 + 46, py0 + 42, px0 + 46 + tag_w, py0 + 100), radius=29, fill=accent + (255,))
        img.alpha_composite(panel)
        d = ImageDraw.Draw(img)
        d.text((px0 + 68, py0 + 52), tag, font=f_tag, fill=aink + (255,))
        f_big2, lines, ts = _fit_title(d, title, w - 230, 4, title_size - 8)
        ty = py0 + 136
        for ln in lines:
            d.text((px0 + 48, ty), ln, font=f_big2, fill=INK + (255,))
            ty += int(ts * 1.26)
        d.rectangle((px0 + 48, py1 - 112, px0 + 168, py1 - 104), fill=accent + (255,))
        d.text((px0 + 48, py1 - 86), sub, font=_font(34, False), fill=(80, 96, 120, 255))
    _footer(img, dark=True)


def _cover_from_ai(ai_png: Path, size: tuple[int, int], st: dict, variant: int, tag: str, title: str, sub: str, title_size: int) -> Image.Image | None:
    """把 AI 配图裁成封面底图，叠加蒙版与品牌版式；失败返回 None。"""
    try:
        from PIL import ImageOps

        base = Image.open(ai_png).convert("RGBA")
        base = ImageOps.fit(base, size, method=Image.LANCZOS)
        base.alpha_composite(_scrim(size[0], size[1]))
        _draw_cover(base, st, variant, tag, title, sub, title_size)
        return base
    except Exception:
        return None


def _ai_cover_prompt(title: str, biz: str, kind: str) -> str:
    return (
        f"为{kind}封面生成一张高质量背景图。主题：{title}；业务方向：{biz}。"
        "现代科技感与人文质感结合，构图简洁、有留白，品牌色为科技蓝和活力橙；"
        "画面不要出现任何文字、字母、数字、水印、logo；下方 1/3 留作深色文字区。"
    )


def make_slides(content: dict, slides_dir: Path, cfg: dict | None = None, include_cover: bool = True) -> list[Path]:
    """生成 5 张竖屏幻灯片：封面 + 3 个要点 + 收尾（4 套配色 × 4 种排版轮换）。"""
    slides_dir.mkdir(parents=True, exist_ok=True)
    from . import visual

    biz = content.get("biz") or "湖南创芯"
    title = content.get("title") or ""
    script = content.get("script") or ""
    st, variant = _pick_style(content)
    accent, aink = st["accent"], st["accent_ink"]
    points = []
    for line in script.splitlines():
        m = re.match(r"\s*\d+[–\-—]\d+s\s*要点[①②③]：(.+)$", line)
        if m:
            points.append(m.group(1).strip())
    if len(points) < 3:
        points = ["把流程拆清楚，每一步都有工具", "把审美练出来，镜头节奏说话", "把作品攒起来，用成片证明"].copy()
    cta = "想了解课程和项目，评论区或私信「了解」。"
    for line in script.splitlines():
        if "收尾：" in line:
            cta = line.split("收尾：", 1)[1].strip()
    ai_notice = content.get("ai_notice") or "本内容含 AI 生成内容，已按平台要求添加标识。"
    out: list[Path] = []

    # 1) 封面（AI 视频开场时跳过封面页，由 AI 开场片段替代）
    if include_cover:
        img = None
        if cfg and visual.image_enabled(cfg):
            bg_png = slides_dir / "cover_ai.png"
            isize = (visual.image_cfg(cfg).get("size") or "1024x1536")
            if visual.generate(cfg, _ai_cover_prompt(title, biz, "短视频"), bg_png, size=isize, content_id=int(content.get("id") or 0)):
                img = _cover_from_ai(bg_png, (W, H), st, variant, f"{biz} · 内容拆解", title, "一条内容，讲清一个做法", 86)
        if img is None:
            img = _bg(W, H, st, variant)
            _draw_cover(img, st, variant, f"{biz} · 内容拆解", title, "一条内容，讲清一个做法", 86)
        _draw_ai_badge(img, right=W - 48, top=96, size=30, dark=True)
        p = slides_dir / "s1.png"
        img.convert("RGB").save(p, quality=92)
        out.append(p)

    # 2-4) 要点页
    for i, pt in enumerate(points[:3]):
        if variant == 0:
            img = Image.new("RGBA", (W, H), st["soft"] + (255,))
            band = _vgrad(W, 300, st["band"][0], st["band"][1])
            img.alpha_composite(band, (0, 0))
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            d.text((48, 170), f"0{i + 1}", font=_font(150, True), fill=(255, 255, 255, 40))
            d.text((52, 64), f"要点 {i + 1} / 3", font=_font(30, True), fill=(255, 255, 255, 230))
            f_pt = _font(64, True)
            lines = _wrap(d, pt, f_pt, W - 140)[:6]
            y = 520 if len(lines) <= 4 else 470
            for ln in lines:
                d.text((52, y), ln, font=f_pt, fill=st["ink"] + (255,))
                y += 98
            d.rounded_rectangle((52, y + 26, 152, y + 34), radius=4, fill=accent + (255,))
            d.text((52, y + 80), f"{biz} · {title[:16]}", font=_font(28, False), fill=st["muted"] + (255,))
            img.alpha_composite(layer)
            _footer(img, dark=False)
            _draw_ai_badge(img, right=W - 48, top=64, size=28, dark=True)
        elif variant == 1:
            img = Image.new("RGBA", (W, H), st["soft"] + (255,))
            d = ImageDraw.Draw(img)
            d.rectangle((0, 0, 34, H), fill=accent + (255,))
            d.text((W - 350, 60), f"0{i + 1}", font=_font(230, True), fill=st["band"][1] + (28,))
            f_tag = _font(30, True)
            tag = f"要点 {i + 1} / 3"
            tw = int(d.textlength(tag, font=f_tag)) + 48
            d.rounded_rectangle((96, 132, 96 + tw, 132 + 58), radius=29, fill=st["band"][1] + (255,))
            d.text((120, 142), tag, font=f_tag, fill=(255, 255, 255, 255))
            f_pt = _font(68, True)
            lines = _wrap(d, pt, f_pt, W - 190)[:6]
            y = 540 if len(lines) <= 4 else 470
            for ln in lines:
                d.text((96, y), ln, font=f_pt, fill=st["ink"] + (255,))
                y += 104
            d.rounded_rectangle((96, y + 28, 236, y + 38), radius=5, fill=accent + (255,))
            d.text((96, y + 86), f"{biz} · {title[:16]}", font=_font(28, False), fill=st["muted"] + (255,))
            for k in range(3):
                cx = 96 + k * 54
                d.ellipse((cx, H - 156, cx + 24, H - 132), fill=(accent + (255,)) if k == i else (208, 220, 234, 255))
            _footer(img, dark=False)
            _draw_ai_badge(img, right=W - 48, top=64, size=28, dark=True)
        elif variant == 2:
            img = _bg(W, H, st, 2)
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            f_tag = _font(30, True)
            tag = f"要点 {i + 1} / 3"
            tw = int(d.textlength(tag, font=f_tag)) + 48
            d.rounded_rectangle((60, 150, 60 + tw, 208), radius=29, fill=accent + (255,))
            d.text((84, 160), tag, font=f_tag, fill=aink + (255,))
            d.text((W - 370, 210), f"0{i + 1}", font=_font(230, True), fill=(255, 255, 255, 26))
            f_pt = _font(70, True)
            lines = _wrap(d, pt, f_pt, W - 140)[:6]
            y = 560 if len(lines) <= 4 else 500
            for ln in lines:
                d.text((60, y), ln, font=f_pt, fill=WHITE + (255,))
                y += 108
            d.rounded_rectangle((60, y + 42, 200, y + 50), radius=4, fill=accent + (255,))
            for k in range(3):
                bx = 60 + k * 124
                d.rounded_rectangle((bx, H - 268, bx + 98, H - 258), radius=5, fill=(accent + (255,)) if k == i else (255, 255, 255, 64))
            d.text((60, y + 98), f"{biz} · {title[:16]}", font=_font(28, False), fill=(220, 232, 248, 230))
            img.alpha_composite(layer)
            _footer(img, dark=True)
            _draw_ai_badge(img, right=W - 48, top=96, size=28, dark=True)
        else:
            img = Image.new("RGBA", (W, H), st["soft"] + (255,))
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            f_tag = _font(30, True)
            tag = f"要点 {i + 1} / 3"
            tw = int(d.textlength(tag, font=f_tag)) + 48
            d.rounded_rectangle((60, 148, 60 + tw, 206), radius=29, fill=st["band"][1] + (255,))
            d.text((84, 158), tag, font=f_tag, fill=(255, 255, 255, 255))
            d.rounded_rectangle((60, 286, W - 60, 1388), radius=44, fill=WHITE + (255,), outline=(224, 232, 244, 255), width=2)
            d.rounded_rectangle((60, 330, 84, 1344), radius=12, fill=accent + (255,))
            f_pt = _font(66, True)
            lines = _wrap(d, pt, f_pt, W - 260)[:6]
            y = 560 if len(lines) <= 4 else 500
            for ln in lines:
                d.text((130, y), ln, font=f_pt, fill=st["ink"] + (255,))
                y += 102
            d.text((130, y + 76), f"{biz} · {title[:16]}", font=_font(28, False), fill=st["muted"] + (255,))
            img.alpha_composite(layer)
            _footer(img, dark=False)
            _draw_ai_badge(img, right=W - 48, top=64, size=28, dark=True)
        p = slides_dir / f"s{i + 2}.png"
        img.convert("RGB").save(p, quality=92)
        out.append(p)

    # 5) 收尾页
    img = _bg(W, H, st, variant)
    _paste_logo_pill(img, (66, 108), 56)
    d = ImageDraw.Draw(img)
    cta_line = cta if len(cta) <= 26 else "评论区或私信「了解」"
    f_cta = _font(36, True)
    if variant == 0:
        d.text((52, 620), "先练手，再谈作品", font=_font(78, True), fill=WHITE + (255,))
        d.text((52, 730), "想看完整流程，评论区或私信「了解」", font=_font(40, False), fill=(196, 218, 244, 245))
        cw_ = int(d.textlength(cta_line, font=f_cta)) + 88
        d.rounded_rectangle((52, 900, 52 + cw_, 988), radius=44, fill=accent + (255,))
        d.text((96, 918), cta_line, font=f_cta, fill=aink + (255,))
        d.text((52, 1080), ai_notice[:34], font=_font(26, False), fill=(170, 195, 225, 235))
    elif variant == 1:
        _ctext(d, W // 2, 590, "先练手，再谈作品", _font(80, True), WHITE + (255,))
        d.rounded_rectangle(((W - 160) // 2, 720, (W + 160) // 2, 728), radius=4, fill=accent + (255,))
        _ctext(d, W // 2, 768, "想看完整流程，评论区或私信「了解」", _font(40, False), (196, 218, 244, 245))
        cw_ = int(d.textlength(cta_line, font=f_cta)) + 88
        d.rounded_rectangle(((W - cw_) // 2, 900, (W + cw_) // 2, 988), radius=44, fill=accent + (255,))
        _ctext(d, W // 2, 918, cta_line, f_cta, aink + (255,))
        _ctext(d, W // 2, 1060, ai_notice[:34], _font(26, False), (170, 195, 225, 235))
    elif variant == 2:
        d.rounded_rectangle((60, 520, 74, 900), radius=7, fill=accent + (255,))
        d.text((120, 530), "先练手，", font=_font(94, True), fill=WHITE + (255,))
        d.text((120, 656), "再谈作品。", font=_font(94, True), fill=WHITE + (255,))
        d.text((122, 812), "想看完整流程，评论区或私信「了解」", font=_font(40, False), fill=(196, 218, 244, 245))
        cw_ = int(d.textlength(cta_line, font=f_cta)) + 88
        d.rounded_rectangle((120, 920, 120 + cw_, 1008), radius=44, fill=accent + (255,))
        d.text((164, 938), cta_line, font=f_cta, fill=aink + (255,))
        d.text((120, 1070), ai_notice[:34], font=_font(26, False), fill=(170, 195, 225, 235))
    else:
        panel = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        pd = ImageDraw.Draw(panel)
        pd.rounded_rectangle((54, 420, W - 54, 1270), radius=44, fill=(255, 255, 255, 246))
        img.alpha_composite(panel)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((110, 500, 124, 860), radius=7, fill=accent + (255,))
        d.text((170, 510), "先练手，", font=_font(88, True), fill=INK + (255,))
        d.text((170, 632), "再谈作品。", font=_font(88, True), fill=INK + (255,))
        d.text((172, 790), "想看完整流程，评论区或私信「了解」", font=_font(38, False), fill=(86, 102, 126, 255))
        cw_ = int(d.textlength(cta_line, font=f_cta)) + 88
        d.rounded_rectangle((172, 930, 172 + cw_, 1018), radius=44, fill=accent + (255,))
        d.text((216, 948), cta_line, font=f_cta, fill=aink + (255,))
        d.text((60, 1330), ai_notice[:38], font=_font(25, False), fill=(226, 235, 246, 240))
    _footer(img, dark=True)
    _draw_ai_badge(img, right=W - 48, top=96, size=30, dark=True)
    p = slides_dir / "s5.png"
    img.convert("RGB").save(p, quality=92)
    out.append(p)
    return out


def make_cards(content: dict, out_dir: Path, cfg: dict | None = None) -> list[Path]:
    """小红书图文卡 3 张（1080×1440，4 套配色 × 4 种排版轮换）。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    from . import visual

    biz = content.get("biz") or "湖南创芯"
    title = content.get("title") or ""
    script = content.get("script") or ""
    st, variant = _pick_style(content)
    accent, aink = st["accent"], st["accent_ink"]
    points = []
    for line in script.splitlines():
        m = re.match(r"\s*\d+[–\-—]\d+s\s*要点[①②③]：(.+)$", line)
        if m:
            points.append(m.group(1).strip())
    if len(points) < 3:
        points = ["把流程拆清楚，每一步都有工具", "把审美练出来，镜头节奏说话", "把作品攒起来，用成片证明"].copy()
    ai_notice = content.get("ai_notice") or "本内容含 AI 生成内容，已按平台要求添加标识。"
    copy = content.get("copy") or {}
    xhs = copy.get("xiaohongshu", {}) if isinstance(copy, dict) else {}
    tags = (xhs.get("hashtags") or "#AIGC #内容创作 #湖南创芯").split()
    out: list[Path] = []

    # 卡片 1：封面
    img = None
    if cfg and visual.image_enabled(cfg):
        bg_png = out_dir / "cover_ai.png"
        isize = (visual.image_cfg(cfg).get("size") or "1024x1536")
        if visual.generate(cfg, _ai_cover_prompt(title, biz, "小红书图文"), bg_png, size=isize, content_id=int(content.get("id") or 0)):
            img = _cover_from_ai(bg_png, (CW, CH), st, variant, f"{biz} · 实操笔记", title, "3 个要点，一次讲清", 92)
    if img is None:
        img = _bg(CW, CH, st, variant)
        _draw_cover(img, st, variant, f"{biz} · 实操笔记", title, "3 个要点，一次讲清", 92)
    _draw_ai_badge(img, right=CW - 48, top=86, size=26, dark=True)
    p = out_dir / "card_1.png"
    img.convert("RGB").save(p, quality=93)
    out.append(p)

    # 卡片 2：3 个要点
    if variant == 0:
        img = Image.new("RGBA", (CW, CH), st["soft"] + (255,))
        d = ImageDraw.Draw(img)
        band = _vgrad(CW, 240, st["band"][0], st["band"][1])
        img.alpha_composite(band, (0, 0))
        d = ImageDraw.Draw(img)
        d.text((60, 78), "3 个要点", font=_font(64, True), fill=WHITE + (255,))
        d.text((62, 162), f"{biz} · {title[:18]}", font=_font(28, False), fill=(200, 218, 240, 240))
        y = 300
        for i, pt in enumerate(points[:3]):
            d.rounded_rectangle((60, y, CW - 60, y + 300), radius=32, fill=WHITE + (255,), outline=(219, 228, 242, 255), width=2)
            d.ellipse((96, y + 44, 176, y + 124), fill=st["band"][1] + (255,))
            d.text((118, y + 58), str(i + 1), font=_font(44, True), fill=WHITE + (255,))
            f_pt = _font(44, True)
            lines = _wrap(d, pt, f_pt, CW - 260)[:4]
            ty = y + 56
            for ln in lines:
                d.text((208, ty), ln, font=f_pt, fill=st["ink"] + (255,))
                ty += 62
            y += 336
        _footer(img, dark=False)
        _draw_ai_badge(img, right=CW - 48, top=64, size=24, dark=True)
    elif variant == 1:
        img = Image.new("RGBA", (CW, CH), st["soft"] + (255,))
        d = ImageDraw.Draw(img)
        d.rectangle((0, 0, 26, CH), fill=accent + (255,))
        d.text((64, 66), "3 个要点", font=_font(68, True), fill=st["ink"] + (255,))
        d.rectangle((66, 162, 196, 170), fill=accent + (255,))
        d.text((66, 190), f"{biz} · {title[:20]}", font=_font(28, False), fill=st["muted"] + (255,))
        y = 290
        for i, pt in enumerate(points[:3]):
            d.text((66, y - 14), f"0{i + 1}", font=_font(86, True), fill=st["band"][1] + (255,))
            f_pt = _font(46, True)
            lines = _wrap(d, pt, f_pt, CW - 330)[:4]
            ty = y + 8
            for ln in lines:
                d.text((232, ty), ln, font=f_pt, fill=st["ink"] + (255,))
                ty += 64
            if i < 2:
                d.line((66, y + 286, CW - 66, y + 286), fill=(220, 229, 242, 255), width=2)
            y += 320
        _footer(img, dark=False)
        _draw_ai_badge(img, right=CW - 48, top=64, size=24, dark=True)
    elif variant == 2:
        img = _bg(CW, CH, st, 1)
        layer = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.text((60, 70), "3 个要点", font=_font(68, True), fill=WHITE + (255,))
        d.text((62, 164), f"{biz} · {title[:20]}", font=_font(28, False), fill=(214, 228, 246, 240))
        y = 280
        for i, pt in enumerate(points[:3]):
            d.rounded_rectangle((60, y, CW - 60, y + 300), radius=32, fill=(255, 255, 255, 26), outline=(255, 255, 255, 56), width=2)
            d.ellipse((96, y + 44, 176, y + 124), fill=accent + (255,))
            d.text((117, y + 58), str(i + 1), font=_font(44, True), fill=aink + (255,))
            f_pt = _font(46, True)
            lines = _wrap(d, pt, f_pt, CW - 270)[:4]
            ty = y + 56
            for ln in lines:
                d.text((208, ty), ln, font=f_pt, fill=WHITE + (255,))
                ty += 64
            y += 336
        img.alpha_composite(layer)
        _footer(img, dark=True)
        _draw_ai_badge(img, right=CW - 48, top=64, size=24, dark=True)
    else:
        img = Image.new("RGBA", (CW, CH), st["soft"] + (255,))
        layer = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.rounded_rectangle((54, 56, CW - 54, 1330), radius=44, fill=WHITE + (255,), outline=(226, 233, 244, 255), width=2)
        d.text((100, 96), "3 个要点", font=_font(64, True), fill=st["ink"] + (255,))
        d.text((102, 184), f"{biz} · {title[:20]}", font=_font(28, False), fill=st["muted"] + (255,))
        d.rounded_rectangle((100, 240, CW - 100, 244), radius=2, fill=(224, 232, 244, 255))
        y = 300
        for i, pt in enumerate(points[:3]):
            f_tag = _font(36, True)
            badge = f"0{i + 1}"
            bw = int(d.textlength(badge, font=f_tag)) + 40
            d.rounded_rectangle((100, y + 6, 100 + bw, y + 58), radius=26, fill=accent + (255,))
            d.text((120, y + 14), badge, font=f_tag, fill=aink + (255,))
            f_pt = _font(46, True)
            lines = _wrap(d, pt, f_pt, CW - 280)[:4]
            ty = y + 80
            for ln in lines:
                d.text((100, ty), ln, font=f_pt, fill=st["ink"] + (255,))
                ty += 64
            if i < 2:
                d.rounded_rectangle((100, y + 290, CW - 100, y + 292), radius=1, fill=(228, 235, 245, 255))
            y += 320
        img.alpha_composite(layer)
        _footer(img, dark=False)
        _draw_ai_badge(img, right=CW - 48, top=64, size=24, dark=True)
    p = out_dir / "card_2.png"
    img.convert("RGB").save(p, quality=93)
    out.append(p)

    # 卡片 3：收尾 + 标签
    img = _bg(CW, CH, st, variant)
    _paste_logo_pill(img, (78, 96), 52)
    d = ImageDraw.Draw(img)
    f_chip = _font(30, True)
    f_cta = _font(36, True)
    if variant == 0:
        d.text((62, 480), "先练手，", font=_font(88, True), fill=WHITE + (255,))
        d.text((62, 600), "再谈作品。", font=_font(88, True), fill=WHITE + (255,))
        d.text((64, 770), "想看完整流程，评论区或私信「了解」", font=_font(40, False), fill=(200, 220, 244, 245))
        cl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        cd = ImageDraw.Draw(cl)
        tx, ty = 62, 900
        for tg in tags[:6]:
            w_ = int(d.textlength(tg, font=f_chip)) + 40
            if tx + w_ > CW - 60:
                tx, ty = 62, ty + 70
            cd.rounded_rectangle((tx, ty, tx + w_, ty + 58), radius=29, fill=(255, 255, 255, 34))
            cd.text((tx + 20, ty + 10), tg, font=f_chip, fill=(228, 239, 252, 250))
            tx += w_ + 16
        img.alpha_composite(cl)
        d = ImageDraw.Draw(img)
        d.text((62, CH - 230), ai_notice[:38], font=_font(24, False), fill=(170, 195, 225, 235))
    elif variant == 1:
        _ctext(d, CW // 2, 450, "先练手，再谈作品。", _font(84, True), WHITE + (255,))
        d.rounded_rectangle(((CW - 140) // 2, 590, (CW + 140) // 2, 598), radius=4, fill=accent + (255,))
        _ctext(d, CW // 2, 640, "想看完整流程，评论区或私信「了解」", _font(38, False), (204, 222, 245, 245))
        cl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        cd = ImageDraw.Draw(cl)
        tx, ty = 62, 800
        for tg in tags[:6]:
            w_ = int(d.textlength(tg, font=f_chip)) + 40
            if tx + w_ > CW - 60:
                tx, ty = 62, ty + 70
            cd.rounded_rectangle((tx, ty, tx + w_, ty + 58), radius=29, fill=(255, 255, 255, 34))
            cd.text((tx + 20, ty + 10), tg, font=f_chip, fill=(228, 239, 252, 250))
            tx += w_ + 16
        img.alpha_composite(cl)
        d = ImageDraw.Draw(img)
        d.text((62, CH - 230), ai_notice[:38], font=_font(24, False), fill=(170, 195, 225, 235))
    elif variant == 2:
        d.rounded_rectangle((62, 420, 76, 800), radius=7, fill=accent + (255,))
        d.text((124, 430), "先练手，", font=_font(90, True), fill=WHITE + (255,))
        d.text((124, 552), "再谈作品。", font=_font(90, True), fill=WHITE + (255,))
        d.text((126, 706), "想看完整流程，评论区或私信「了解」", font=_font(38, False), fill=(204, 222, 245, 245))
        cl = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        cd = ImageDraw.Draw(cl)
        tx, ty = 124, 820
        for tg in tags[:6]:
            w_ = int(d.textlength(tg, font=f_chip)) + 40
            if tx + w_ > CW - 60:
                tx, ty = 124, ty + 70
            cd.rounded_rectangle((tx, ty, tx + w_, ty + 58), radius=29, fill=(255, 255, 255, 34))
            cd.text((tx + 20, ty + 10), tg, font=f_chip, fill=(228, 239, 252, 250))
            tx += w_ + 16
        img.alpha_composite(cl)
        d = ImageDraw.Draw(img)
        d.text((124, CH - 230), ai_notice[:38], font=_font(24, False), fill=(170, 195, 225, 235))
    else:
        panel = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        pd = ImageDraw.Draw(panel)
        pd.rounded_rectangle((54, 360, CW - 54, 1180), radius=44, fill=(255, 255, 255, 246))
        img.alpha_composite(panel)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((110, 430, 124, 770), radius=7, fill=accent + (255,))
        d.text((170, 440), "先练手，", font=_font(84, True), fill=INK + (255,))
        d.text((170, 556), "再谈作品。", font=_font(84, True), fill=INK + (255,))
        d.text((172, 698), "想看完整流程，评论区或私信「了解」", font=_font(36, False), fill=(86, 102, 126, 255))
        tx, ty = 172, 790
        for tg in tags[:6]:
            w_ = int(d.textlength(tg, font=f_chip)) + 40
            if tx + w_ > CW - 110:
                tx, ty = 172, ty + 66
            d.rounded_rectangle((tx, ty, tx + w_, ty + 54), radius=27, fill=st["soft"] + (255,), outline=(222, 231, 244, 255), width=2)
            d.text((tx + 20, ty + 9), tg, font=f_chip, fill=(70, 88, 114, 255))
            tx += w_ + 14
        d.text((62, 1240), ai_notice[:38], font=_font(24, False), fill=(226, 235, 246, 240))
    _footer(img, dark=True)
    _draw_ai_badge(img, right=CW - 48, top=88, size=24, dark=True)
    p = out_dir / "card_3.png"
    img.convert("RGB").save(p, quality=93)
    out.append(p)
    return out


# ------------------------------ 视频编码 ------------------------------

def _run_ff(args: list[str], timeout: int = 900) -> tuple[int, str]:
    return engines.run([engines.ffmpeg_bin()] + args, timeout=timeout)


def encode_clip(source: str, overlay: Path, out_mp4: Path, start: float, dur: float, bgm: Path | None = None, band: int = CLIP_BAND) -> tuple[bool, str]:
    """素材切片：原片**完整**居中显示在顶部品牌条下方（四周用原片本身的虚化画面填充），
    叠加层只落在顶部品牌条内 —— 原片的硬字幕、台标、水印一律不遮挡、不裁切。
    原片无音轨或传入 bgm 时用配乐补音轨。"""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    fg_h = H - band
    args = [
        "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{start:.2f}", "-t", f"{dur:.2f}", "-i", source,
        "-loop", "1", "-framerate", "30", "-t", f"{dur:.2f}", "-i", str(overlay),
    ]
    if bgm is not None:
        args += ["-i", str(bgm)]
    fc = (
        "[0:v]split=2[src][bgs];"
        "[bgs]scale=272:480:force_original_aspect_ratio=increase,crop=272:480,boxblur=14:2,scale=1080:1920,eq=brightness=-0.22:saturation=0.82[bg];"
        f"[src]scale={W}:{fg_h}:force_original_aspect_ratio=decrease:force_divisible_by=2,fps=30,format=yuv420p[fg];"
        f"[bg][fg]overlay=(W-w)/2:{band}:shortest=1[b1];"
        "[b1][1:v]overlay=0:0:shortest=1,format=yuv420p[v]"
    )
    args += ["-filter_complex", fc, "-map", "[v]"]
    if bgm is not None:
        args += ["-map", "2:a", "-c:a", "aac", "-b:a", "128k", "-t", f"{dur:.2f}"]
    else:
        args += ["-map", "0:a?", "-c:a", "aac", "-b:a", "128k", "-t", f"{dur:.2f}"]
    args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_mp4)]
    rc, out = _run_ff(args, timeout=900)
    return rc == 0 and out_mp4.exists(), out


def encode_slides(slides: list[Path], out_mp4: Path, per: float = 4.0, audio_path: str | Path | None = None,
                  durations: list[float] | None = None) -> tuple[bool, str]:
    """把幻灯片编码成竖屏视频；durations 可按页指定停留时长（与旁白逐句对齐）。
    不传 audio_path 时只出画面（音轨由 mux_audio 统一合入）。"""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    if durations and len(durations) == len(slides):
        durs = [max(1.0, float(x)) for x in durations]
    else:
        durs = [float(per)] * len(slides)
    total = sum(durs)
    args = ["-y", "-hide_banner", "-loglevel", "error"]
    for s, d in zip(slides, durs):
        args += ["-loop", "1", "-framerate", "30", "-t", f"{d:.3f}", "-i", str(s)]
    if audio_path is not None:
        args += ["-i", str(audio_path)]
    fc = ""
    labels = ""
    for i in range(len(slides)):
        fc += f"[{i}:v]scale={W}:{H},setsar=1,fps=30,format=yuv420p[v{i}];"
        labels += f"[v{i}]"
    fc += f"{labels}concat=n={len(slides)}:v=1:a=0,fade=t=in:st=0:d=0.35,fade=t=out:st={max(0.1, total - 0.4):.2f}:d=0.4[v]"
    args += ["-filter_complex", fc, "-map", "[v]"]
    if audio_path is not None:
        args += ["-map", f"{len(slides)}:a", "-c:a", "aac", "-b:a", "128k"]
    else:
        args += ["-an"]
    args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-t", f"{total:.2f}", "-movflags", "+faststart", str(out_mp4)]
    rc, out = _run_ff(args, timeout=900)
    return rc == 0 and out_mp4.exists(), out


def encode_ai_intro(ai_video: Path, overlay: Path, out_mp4: Path, dur: float = 5.0) -> tuple[bool, str]:
    """把 AI 生成的视频裁成 9:16 开场片段，叠加标题卡 / 品牌胶囊 / AI 角标（不带音轨，音频统一后混）。"""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    args = [
        "-y", "-hide_banner", "-loglevel", "error",
        "-stream_loop", "-1", "-t", f"{dur:.2f}", "-i", str(ai_video),
        "-loop", "1", "-framerate", "30", "-t", f"{dur:.2f}", "-i", str(overlay),
        "-filter_complex",
        f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30,format=yuv420p[bg];"
        f"[bg][1:v]overlay=0:0:shortest=1,format=yuv420p[v]",
        "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-t", f"{dur:.2f}", "-movflags", "+faststart", str(out_mp4),
    ]
    rc, out = _run_ff(args, timeout=900)
    return rc == 0 and out_mp4.exists(), out


def concat_videos(parts: list[Path], out_mp4: Path) -> tuple[bool, str]:
    """把同规格的若干 mp4 片段首尾相接（先流复制，失败则重编码）。"""
    if len(parts) == 1:
        try:
            if parts[0].resolve() != out_mp4.resolve():
                out_mp4.write_bytes(parts[0].read_bytes())
            return True, ""
        except Exception as e:  # noqa: BLE001
            return False, str(e)
    lst = out_mp4.parent / "concat_list.txt"
    lst.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in parts), encoding="utf-8")
    base = ["-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst)]
    rc, out = _run_ff(base + ["-an", "-c:v", "copy", str(out_mp4)], timeout=900)
    if rc == 0 and out_mp4.exists() and out_mp4.stat().st_size > 10000:
        return True, out
    rc, out = _run_ff(base + ["-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", str(out_mp4)], timeout=900)
    return rc == 0 and out_mp4.exists(), out


def mux_audio(video_mp4: Path, audio_path: str | Path, out_mp4: Path, total: float) -> tuple[bool, str]:
    """给画面合入音轨（配乐 / 配乐+旁白），输出带 faststart 的成片。"""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    args = [
        "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video_mp4), "-i", str(audio_path),
        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
        "-t", f"{total:.2f}", "-movflags", "+faststart", str(out_mp4),
    ]
    rc, out = _run_ff(args, timeout=900)
    return rc == 0 and out_mp4.exists(), out


def _extract_cover(video: Path, cover: Path, at: float = 1.0) -> bool:
    rc, _o = _run_ff(["-y", "-hide_banner", "-loglevel", "error", "-ss", f"{at:.2f}", "-i", str(video), "-frames:v", "1", "-q:v", "2", str(cover)], timeout=120)
    return rc == 0 and cover.exists()


def _content_dir(day: str, cid: int) -> Path:
    d = paths.workspace() / "outbox" / day / f"c{cid:04d}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _rel(p: Path) -> str:
    return p.resolve().relative_to(paths.workspace().resolve()).as_posix()


def _ai_video_prompt(content: dict, st: dict) -> str:
    title = content.get("title") or ""
    biz = content.get("biz") or ""
    return (
        f"为竖屏短视频生成一段开场画面。内容主题：{title}；业务方向：{biz}。"
        "真实拍摄质感，光线自然，镜头缓慢推进，画面干净有高级感；"
        "不要出现任何文字、字幕、水印、logo；9:16 竖屏构图。"
    )


def _silence_pauses(path: str, start: float, dur: float) -> list[tuple[float, float]]:
    """用 silencedetect 找语句停顿（静音区间），返回局部时间 (start, end) 列表。"""
    try:
        rc, out = _run_ff([
            "-hide_banner", "-nostats", "-ss", f"{max(0.0, start):.2f}", "-t", f"{dur:.2f}", "-i", path,
            "-vn", "-af", "silencedetect=noise=-32dB:d=0.28", "-f", "null", "-",
        ], timeout=240)
    except Exception:  # noqa: BLE001
        return []
    if rc != 0 or "silence_" not in out:
        return []
    res: list[tuple[float, float]] = []
    cur = None
    for line in out.splitlines():
        m = re.search(r"silence_(start|end):\s*(-?[\d.]+)", line)
        if not m:
            continue
        t = max(0.0, float(m.group(2)))
        if m.group(1) == "start":
            cur = t
        elif cur is not None:
            if 0.0 <= t - cur <= 3.0:
                res.append((cur, t))
            cur = None
    if cur is not None and dur - cur > 0.2:
        res.append((cur, dur))
    return res


def _audio_valleys(path: str, start: float, dur: float) -> list[float]:
    """检测音频能量谷底（换气 / 句间停顿），返回局部时间点（秒）。纯标准库解码 PCM 算 RMS，不依赖 numpy。"""
    import array
    import math
    import statistics
    import subprocess
    import tempfile
    import wave

    tmp = Path(tempfile.gettempdir()) / f"cx_valley_{abs(hash((path, round(start, 1), round(dur, 1)))) % 100000000}.wav"
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if __import__("os").name == "nt" else 0
    try:
        subprocess.run(
            [engines.ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "quiet",
             "-ss", f"{max(0.0, start):.2f}", "-t", f"{dur:.2f}", "-i", path,
             "-vn", "-ac", "1", "-ar", "16000", str(tmp)],
            timeout=150, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags,
        )
        with wave.open(str(tmp), "rb") as w:
            data = array.array("h")
            data.frombytes(w.readframes(w.getnframes()))
        tmp.unlink(missing_ok=True)
    except Exception:  # noqa: BLE001
        try:
            tmp.unlink(missing_ok=True)
        except Exception:  # noqa: BLE001
            pass
        return []
    if len(data) < 16000:
        return []
    step = 1280  # 80ms 一帧
    prof = []
    for i in range(0, len(data) - step + 1, step):
        seg = data[i:i + step:2]
        prof.append(math.sqrt(sum(x * x for x in seg) / max(1, len(seg))))
    if len(prof) < 14:
        return []
    out: list[float] = []
    last = -9.0
    w = 6  # ±0.48s 邻域
    for i in range(w, len(prof) - w):
        v = prof[i]
        loc = prof[max(0, i - 20):i + 21]
        if v > min(prof[i - w:i]) or v > min(prof[i + 1:i + 1 + w]):
            continue
        if v >= statistics.mean(loc) * 0.55 or v >= statistics.median(prof[i - w:i + 1 + w]) * 0.75:
            continue
        t = (i + 0.5) * 0.08
        if t - last >= 0.7:
            out.append(round(t, 2))
            last = t
    return out


def _scene_cuts(path: str, start: float, dur: float) -> list[float]:
    """镜头切换点（局部时间），用于让切入切出落在换镜头处，不切半句/半镜头。"""
    try:
        rc, out = _run_ff(["-hide_banner", "-nostats", "-ss", f"{max(0.0, start):.2f}", "-t", f"{dur:.2f}", "-i", path,
                           "-an", "-vf", "select='gt(scene,0.22)',showinfo", "-f", "null", "-"], timeout=240)
    except Exception:  # noqa: BLE001
        return []
    if rc != 0:
        return []
    return [round(float(x), 2) for x in re.findall(r"pts_time:([\d.]+)", out)]


def _clip_window(src_path: str, src_dur: float, dur: float, day: str, cid: int) -> tuple[float, float, bool]:
    """切片取景：随机候选点 → 吸附到附近的句间停顿（音频能量谷底 / 静音 / 镜头切换），
    开始与结尾都尽量落在自然停顿处，避免从半句话切起、把一句话切断导致「话音不同步」。
    返回 (start, dur, snapped)。"""
    max_start = max(0.0, float(src_dur) - dur - 1.0)
    if max_start <= 1.0:
        return 0.0, max(1.0, min(dur, float(src_dur) or dur)), False
    h = int(hashlib.md5(f"{day}-{cid}-off".encode()).hexdigest()[:6], 16)
    cand = 2.5 + (h % max(1, int(max_start - 2.5)))
    win_from = max(0.5, cand - 6.0)
    win_len = min(dur + 16.0, float(src_dur) - win_from - 0.1)
    points: list[float] = []
    try:
        points += [win_from + a + (b - a) / 2.0 for a, b in _silence_pauses(src_path, win_from, win_len) if 0.2 <= (b - a) <= 2.6]
    except Exception:  # noqa: BLE001
        pass
    try:
        points += [win_from + t for t in _audio_valleys(src_path, win_from, win_len)]
    except Exception:  # noqa: BLE001
        pass
    try:
        points += [win_from + t for t in _scene_cuts(src_path, win_from, win_len)]
    except Exception:  # noqa: BLE001
        pass
    starts = [p for p in points if 1.0 <= p <= max_start and abs(p - cand) <= 5.0]
    if not starts:
        return round(cand, 2), dur, False
    s = min(starts, key=lambda p: abs(p - cand))
    end_pts = [p for p in points if 15.0 <= (p - s) <= 28.0 and abs(p - (s + dur)) <= 3.5]
    if end_pts:
        e = min(end_pts, key=lambda p: abs(p - (s + dur)))
        return round(s, 2), round(e - s, 2), True
    return round(s, 2), dur, True


def render_content(cid: int, cfg: dict | None = None) -> dict:
    """渲染一条内容（按 type 分流），返回需写回 contents 表的数据。"""
    cfg = cfg or cfgmod.load_config()
    row = db.one("SELECT * FROM contents WHERE id=?", (cid,))
    if not row:
        return {"ok": False, "error": "内容不存在"}
    from . import audio, visual

    cdir = _content_dir(row["day"], cid)
    content = dict(row)
    content["copy"] = db.jloads(row["copy_json"], {})
    overlay = make_overlay(content, cdir / "overlay.png")
    ctype = row["type"]
    result: dict = {"ok": True, "type_used": ctype}
    policy = str((cfg.get("visual") or {}).get("material_policy") or "auto").lower()
    allow_ai = bool(cfg.get("_allow_ai", True))
    # 素材策略 local：不调 AI 图像/视频；本次未授权 AI（生成前确认 / 自动任务）：图像/视频/旁白全部跳过
    cfg_eff = cfg
    if (policy == "local" or not allow_ai) and (visual.image_enabled(cfg) or visual.video_enabled(cfg) or audio.tts_enabled(cfg)):
        cfg_eff = copy.deepcopy(cfg)
        if visual.image_enabled(cfg):
            cfg_eff["visual"]["image"]["enabled"] = False
        if visual.video_enabled(cfg):
            cfg_eff["visual"]["video"]["enabled"] = False
        if not allow_ai:
            cfg_eff.setdefault("tts", {})["enabled"] = False
    try:
        if ctype == "clip":
            srcs = materials.find_clip_sources(cfg)
            prefer_ai = policy == "ai" and (visual.video_enabled(cfg_eff) or visual.image_enabled(cfg_eff))
            if not srcs or prefer_ai:
                ctype = "theme"
            else:
                # 语义匹配选素材：内容标题/业务线/脚本 与 素材名/标签/业务线 的重合度；无信号才按哈希轮换
                src, match_note = materials.pick_clip_source(srcs, content, row["day"], cid)
                if not src:
                    ctype = "theme"
                else:
                    dur = 22.0
                    start, dur, snapped = _clip_window(src["path"], float(src.get("duration") or 0), dur, row["day"], cid)
                    out = cdir / "video.mp4"
                    bgm = None
                    try:
                        pinfo = engines.probe(src["path"])
                        if not pinfo.get("has_audio"):
                            bgm = audio.make_bgm(cdir / "bgm.wav", dur, seed=f"{row['day']}-{cid}-clip", mood=0)
                    except Exception:
                        bgm = None
                    clip_overlay = make_clip_overlay(content, cdir / "clip_overlay.png")
                    ok, log = encode_clip(src["path"], clip_overlay, out, start, dur, bgm=bgm)
                    if not ok:
                        # 内置失败时退化为主题成片，保证当日不断供
                        ctype = "theme"
                    else:
                        note = f"切片来源：{Path(src['path']).name} @ {start:.1f}s（{dur:.1f}s）"
                        if match_note:
                            note += f" · {match_note}"
                        if snapped:
                            note += " · 切点已对齐停顿"
                        if bgm is not None:
                            note += " · 原片无音轨已补配乐"
                        result.update(
                            type_used="clip",
                            video_path=_rel(out),
                            duration=dur,
                            size_kb=int(out.stat().st_size / 1024),
                            width=W,
                            height=H,
                            material_ids=[src["id"]],
                            source_note=note,
                        )
                        # 封面：从成片真实画面抽一帧（已含顶部品牌条），抽帧失败再用叠加层兜底
                        cov = cdir / "cover.jpg"
                        if not _extract_cover(out, cov, 1.0):
                            Image.open(clip_overlay).convert("RGB").save(cov, "JPEG", quality=90)
                        result["cover_path"] = _rel(cov)
        if ctype == "theme":
            st, variant = _pick_style(content)
            cid0 = int(row["id"])
            audio_dir = cdir / "audio"
            audio_dir.mkdir(parents=True, exist_ok=True)
            # 1) 逐句合成旁白（启用 TTS 时）：用于逐页停留时长对齐与 SRT 字幕
            lines = audio.script_lines(content.get("script") or "")
            pts = lines.get("points") or ["", "", ""]
            line_keys = ["hook", "p1", "p2", "p3", "cta"]
            line_texts = [lines.get("hook") or "", pts[0] if len(pts) > 0 else "", pts[1] if len(pts) > 1 else "", pts[2] if len(pts) > 2 else "", lines.get("cta") or ""]
            vo: dict[str, dict] = {}
            for k, txt in zip(line_keys, line_texts):
                fp = audio_dir / f"vo_{k}.mp3"
                try:
                    if fp.exists():
                        fp.unlink()
                except Exception:
                    pass
                vo[k] = audio.synthesize_line(cfg_eff, txt, fp, content_id=cid0)
            # 2) 可选 AI 视频开场：时长与钩子旁白对齐（旁白比设定长则循环延长开场）
            vc = visual.video_cfg(cfg_eff)
            ai_intro = None
            ai_note = ""
            ai_dur = 5.0
            try:
                ai_dur = max(3.0, min(10.0, float(vc.get("duration") or 5)))
            except Exception:
                ai_dur = 5.0
            if visual.video_enabled(cfg_eff):
                ai_raw = cdir / "ai_broll.mp4"
                try:
                    if ai_raw.exists():
                        ai_raw.unlink()
                except Exception:
                    pass
                okv, vmsg = visual.generate_video(cfg_eff, _ai_video_prompt(content, st), ai_raw, duration=int(round(ai_dur)), content_id=cid0)
                if okv and ai_raw.exists() and engines.probe(str(ai_raw)).get("ok"):
                    hook_d = float(vo.get("hook", {}).get("duration") or 0)
                    intro_dur = min(15.0, max(ai_dur, hook_d + 0.8)) if hook_d else ai_dur
                    seg = cdir / "ai_intro.mp4"
                    oki, _logi = encode_ai_intro(ai_raw, overlay, seg, intro_dur)
                    if oki:
                        ai_intro = seg
                        ai_dur = intro_dur
                    else:
                        ai_note = "AI 视频编码失败，已回退模板"
                else:
                    ai_note = f"AI 视频生成未成功，已回退模板（{str(vmsg)[:50]}）"
            include_cover = ai_intro is None
            slides = make_slides(content, cdir / "slides", cfg_eff, include_cover=include_cover)
            slide_keys = line_keys if include_cover else ["p1", "p2", "p3", "cta"]
            if len(slide_keys) != len(slides):
                slide_keys = (slide_keys + ["p1", "p2", "p3", "cta", "cta"])[: len(slides)]
            slide_texts = {k: txt for k, txt in zip(line_keys, line_texts)}
            slide_durs: list[float] = []
            for k in slide_keys:
                vd = float(vo.get(k, {}).get("duration") or 0)
                base = 3.8 if k == "hook" else (3.2 if k == "cta" else 4.0)
                slide_durs.append(round(max(base, vd + 0.9) if vd else base, 2))
            base_ai = ai_dur if ai_intro is not None else 0.0
            total = base_ai + sum(slide_durs)
            # 3) 逐句旁白按页时长排成一条音轨（未启用/失败时为空 → 纯配乐）
            slots: list[dict] = []
            if ai_intro is not None:
                slots.append({"path": vo.get("hook", {}).get("path") or "", "dur": ai_dur})
            for k, d in zip(slide_keys, slide_durs):
                slots.append({"path": vo.get(k, {}).get("path") or "", "dur": d})
            voice_track = audio.build_voice_track(slots, audio_dir) if any(s.get("path") for s in slots) else None
            bgm = audio.make_bgm(audio_dir / "bgm.wav", total, seed=f"{row['day']}-{cid}", mood=STYLES.index(st) if st in STYLES else 0)
            aud_path = audio.mix_voice_and_bgm(str(voice_track) if voice_track else "", bgm, audio_dir, total, delay_ms=0 if voice_track else 350)
            slides_mp4 = cdir / "slides_video.mp4"
            ok, log = encode_slides(slides, slides_mp4, per=4.0, durations=slide_durs)
            if not ok:
                return {"ok": False, "error": "主题成片编码失败：" + log[-300:]}
            if ai_intro is not None:
                merged = cdir / "merged.mp4"
                okc, logc = concat_videos([ai_intro, slides_mp4], merged)
                if not okc:
                    return {"ok": False, "error": "AI 开场拼接失败：" + logc[-300:]}
            else:
                merged = slides_mp4
            out = cdir / "video.mp4"
            okm, logm = mux_audio(merged, aud_path, out, total)
            if not okm:
                return {"ok": False, "error": "音轨合成失败：" + logm[-300:]}
            cov = cdir / "cover.jpg"
            if not (ai_intro is not None and _extract_cover(out, cov, 1.0)):
                Image.open(slides[0]).convert("RGB").save(cov, "JPEG", quality=90)
            # 4) SRT 字幕：按每页停留区间写（画面与旁白逐句对齐）
            cues: list[tuple[float, float, str]] = []
            off = 0.0
            if ai_intro is not None:
                htxt = slide_texts.get("hook") or ""
                if htxt:
                    cues.append((0.35, round(max(1.0, ai_dur - 0.25), 2), htxt))
                off = ai_dur
            for k, d in zip(slide_keys, slide_durs):
                t = slide_texts.get(k) or ""
                if t:
                    cues.append((round(off + 0.25, 2), round(off + d - 0.2, 2), t))
                off += d
            srt = audio.write_srt(cdir / "subtitles.srt", cues)
            if srt:
                result["subtitle_path"] = _rel(srt)
            parts = ["主题成片", f"模板「{st['name']}」"]
            if ai_intro is not None:
                parts.append("AI 视频开场")
            parts.append("配乐+旁白" if voice_track else "配乐")
            if policy == "local":
                parts.append("仅本地素材")
            if not allow_ai:
                parts.append("本次未调用 AI")
            if ai_note:
                parts.append(ai_note)
            result.update(
                type_used="theme",
                video_path=_rel(out),
                cover_path=_rel(cov),
                duration=round(total, 1),
                size_kb=int(out.stat().st_size / 1024),
                width=W,
                height=H,
                material_ids=[],
                source_note=" · ".join(parts),
            )
        if ctype == "card":
            cards = make_cards(content, cdir / "cards", cfg_eff)
            cov = cdir / "cover.jpg"
            Image.open(cards[0]).convert("RGB").save(cov, "JPEG", quality=90)
            result.update(
                type_used="card",
                video_path="",
                cover_path=_rel(cov),
                cards=[_rel(c) for c in cards],
                duration=0,
                size_kb=int(sum(c.stat().st_size for c in cards) / 1024),
                width=CW,
                height=CH,
                material_ids=[],
                source_note=f"小红书图文卡（3 张） · 模板「{style_name(content)}」" + (" · 仅本地素材" if policy == "local" else ""),
            )
        result["type"] = result.get("type_used", ctype)
        return result
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
