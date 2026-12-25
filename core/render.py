"""渲染引擎：三条线（切片 / 主题成片 / 图文卡）与统一后处理（水印、AI 标识、竖屏规格）。

- 切片：若 AutoClip 环境就绪则调用其 CLI，否则用内置 FFmpeg 切片（同一套后处理）。
- 主题成片：若 MoneyPrinterTurbo 就绪则调用其 CLI，否则用内置品牌图卡成片。
- 图文卡：Pillow 直接出图（1080×1440）。
"""
from __future__ import annotations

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
    lines: list[str] = []
    for raw in str(text).split("\n"):
        cur = ""
        for token in re.findall(r"[A-Za-z0-9]+|\s+|.", raw):
            if token == "\n":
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


def _brand_slide(day: str, cid: int) -> Image.Image:
    """主题成片封面：深蓝渐变 + 品牌元素。"""
    img = _vgrad(W, H, (9, 24, 48), (0, 74, 150))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse((620, -140, 1220, 460), fill=(255, 255, 255, 16))
    d.ellipse((-260, 1250, 380, 1890), fill=(247, 148, 29, 34))
    d.ellipse((760, 1450, 1120, 1810), fill=(0, 114, 206, 90))
    img.alpha_composite(layer)
    return img


def make_slides(content: dict, slides_dir: Path) -> list[Path]:
    """生成 5 张竖屏幻灯片：封面 + 3 个要点 + 收尾。"""
    slides_dir.mkdir(parents=True, exist_ok=True)
    biz = content.get("biz") or "湖南创芯"
    title = content.get("title") or ""
    script = content.get("script") or ""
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

    # 1) 封面
    img = _brand_slide(content.get("day", ""), content.get("id", 0))
    d = ImageDraw.Draw(img)
    # 顶部 logo
    _paste_logo_pill(img, (66, 104), 56)
    d = ImageDraw.Draw(img)
    # 业务胶囊
    chip = f"{biz} · 内容拆解"
    f_chip = _font(28, True)
    cw_ = int(d.textlength(chip, font=f_chip)) + 44
    d.rounded_rectangle((48, 430, 48 + cw_, 430 + 58), radius=29, fill=ORANGE + (255,))
    d.text((70, 440), chip, font=f_chip, fill=(20, 24, 32, 255))
    # 大标题
    f_big = _font(84, True)
    lines = _wrap(d, title, f_big, W - 120)[:5]
    y = 540
    for i, ln in enumerate(lines):
        d.text((48, y), ln, font=f_big, fill=WHITE + (255,))
        y += 112
    # 副说明
    d.text((52, y + 30), "一条内容，讲清一个做法", font=_font(34, False), fill=(190, 214, 240, 240))
    # 底部装饰线 + 品牌
    d.rectangle((48, H - 150, 168, H - 142), fill=ORANGE + (255,))
    _footer(img, dark=True)
    _draw_ai_badge(img, right=W - 48, top=96, size=30, dark=True)
    p = slides_dir / "s1.png"
    img.convert("RGB").save(p, quality=92)
    out.append(p)

    # 2-4) 要点页
    for i, pt in enumerate(points[:3]):
        img = Image.new("RGBA", (W, H), BG_LIGHT + (255,))
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        # 顶部色带
        band = _vgrad(W, 300, (9, 24, 48), (0, 84, 166))
        img.alpha_composite(band, (0, 0))
        # 大序号
        d.text((48, 170), f"0{i + 1}", font=_font(150, True), fill=(255, 255, 255, 40))
        d.text((52, 64), f"要点 {i + 1} / 3", font=_font(30, True), fill=(255, 255, 255, 230))
        # 正文
        f_pt = _font(64, True)
        lines = _wrap(d, pt, f_pt, W - 140)[:6]
        y = 520 if len(lines) <= 4 else 470
        for ln in lines:
            d.text((52, y), ln, font=f_pt, fill=INK + (255,))
            y += 98
        # 分隔线
        d.rounded_rectangle((52, y + 26, 152, y + 34), radius=4, fill=ORANGE + (255,))
        d.text((52, y + 80), f"{biz} · {title[:16]}", font=_font(28, False), fill=MUTED + (255,))
        img.alpha_composite(layer)
        _footer(img, dark=False)
        _draw_ai_badge(img, right=W - 48, top=64, size=28, dark=True)
        p = slides_dir / f"s{i + 2}.png"
        img.convert("RGB").save(p, quality=92)
        out.append(p)

    # 5) 收尾页
    img = _vgrad(W, H, (8, 22, 44), (3, 66, 132))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse((640, 240, 1340, 940), fill=(255, 255, 255, 14))
    d.ellipse((-200, 1180, 380, 1760), fill=(247, 148, 29, 30))
    img.alpha_composite(layer)
    _paste_logo_pill(img, (66, 108), 56)
    d = ImageDraw.Draw(img)
    d.text((52, 620), "先练手，再谈作品", font=_font(78, True), fill=WHITE + (255,))
    d.text((52, 730), "想看完整流程，评论区或私信「了解」", font=_font(40, False), fill=(196, 218, 244, 245))
    f_cta = _font(36, True)
    cta_line = cta if len(cta) <= 26 else "评论区或私信「了解」"
    cw_ = int(d.textlength(cta_line, font=f_cta)) + 88
    d.rounded_rectangle((52, 900, 52 + cw_, 900 + 88), radius=44, fill=ORANGE + (255,))
    d.text((96, 918), cta_line, font=f_cta, fill=(18, 22, 30, 255))
    d.text((52, 1080), ai_notice[:34], font=_font(26, False), fill=(170, 195, 225, 235))
    _footer(img, dark=True)
    _draw_ai_badge(img, right=W - 48, top=96, size=30, dark=True)
    p = slides_dir / "s5.png"
    img.convert("RGB").save(p, quality=92)
    out.append(p)
    return out


def make_cards(content: dict, out_dir: Path) -> list[Path]:
    """小红书图文卡 3 张（1080×1440）。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    biz = content.get("biz") or "湖南创芯"
    title = content.get("title") or ""
    script = content.get("script") or ""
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
    img = _brand_slide(content.get("day", ""), content.get("id", 0)).resize((CW, CH))
    d = ImageDraw.Draw(img)
    _paste_logo_pill(img, (78, 92), 52)
    d = ImageDraw.Draw(img)
    f_tag = _font(30, True)
    tag = f"{biz} · 实操笔记"
    tw = int(d.textlength(tag, font=f_tag)) + 48
    d.rounded_rectangle((60, 300, 60 + tw, 300 + 62), radius=31, fill=ORANGE + (255,))
    d.text((84, 311), tag, font=f_tag, fill=(20, 24, 32, 255))
    f_big = _font(92, True)
    lines = _wrap(d, title, f_big, CW - 120)[:4]
    y = 430
    for ln in lines:
        d.text((60, y), ln, font=f_big, fill=WHITE + (255,))
        y += 122
    d.text((64, y + 36), "3 个要点，一次讲清", font=_font(38, False), fill=(190, 214, 240, 240))
    d.rectangle((60, CH - 140, 180, CH - 132), fill=ORANGE + (255,))
    _footer(img, dark=True)
    _draw_ai_badge(img, right=CW - 48, top=86, size=26, dark=True)
    p = out_dir / "card_1.png"
    img.convert("RGB").save(p, quality=93)
    out.append(p)

    # 卡片 2：3 个要点
    img = Image.new("RGBA", (CW, CH), BG_LIGHT + (255,))
    d = ImageDraw.Draw(img)
    band = _vgrad(CW, 240, (9, 24, 48), (0, 84, 166))
    img.alpha_composite(band, (0, 0))
    d = ImageDraw.Draw(img)
    d.text((60, 78), "3 个要点", font=_font(64, True), fill=WHITE + (255,))
    d.text((62, 162), f"{biz} · {title[:18]}", font=_font(28, False), fill=(200, 218, 240, 240))
    y = 300
    for i, pt in enumerate(points[:3]):
        d.rounded_rectangle((60, y, CW - 60, y + 300), radius=32, fill=WHITE + (255,), outline=(219, 228, 242, 255), width=2)
        d.ellipse((96, y + 44, 176, y + 124), fill=BLUE + (255,))
        d.text((118, y + 58), str(i + 1), font=_font(44, True), fill=WHITE + (255,))
        f_pt = _font(44, True)
        lines = _wrap(d, pt, f_pt, CW - 260)[:4]
        ty = y + 56
        for ln in lines:
            d.text((208, ty), ln, font=f_pt, fill=INK + (255,))
            ty += 62
        y += 336
    _footer(img, dark=False)
    _draw_ai_badge(img, right=CW - 48, top=64, size=24, dark=True)
    p = out_dir / "card_2.png"
    img.convert("RGB").save(p, quality=93)
    out.append(p)

    # 卡片 3：收尾 + 标签
    img = _vgrad(CW, CH, (8, 22, 44), (3, 66, 132))
    layer = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.ellipse((620, 80, 1220, 680), fill=(255, 255, 255, 14))
    ld.ellipse((-180, 900, 320, 1400), fill=(247, 148, 29, 30))
    img.alpha_composite(layer)
    _paste_logo_pill(img, (78, 96), 52)
    d = ImageDraw.Draw(img)
    d.text((62, 520), "先练手，", font=_font(88, True), fill=WHITE + (255,))
    d.text((62, 640), "再谈作品。", font=_font(88, True), fill=WHITE + (255,))
    d.text((64, 810), "想看完整流程，评论区或私信「了解」", font=_font(40, False), fill=(200, 220, 244, 245))
    # 标签 chips
    x, y = 62, 940
    f_chip = _font(30, True)
    for tg in tags[:6]:
        w_ = int(d.textlength(tg, font=f_chip)) + 40
        if x + w_ > CW - 60:
            x, y = 62, y + 70
        d.rounded_rectangle((x, y, x + w_, y + 58), radius=29, fill=(255, 255, 255, 26))
        d.text((x + 20, y + 10), tg, font=f_chip, fill=(225, 236, 250, 245))
        x += w_ + 16
    d.text((62, CH - 230), ai_notice[:38], font=_font(24, False), fill=(170, 195, 225, 235))
    _footer(img, dark=True)
    _draw_ai_badge(img, right=CW - 48, top=88, size=24, dark=True)
    p = out_dir / "card_3.png"
    img.convert("RGB").save(p, quality=93)
    out.append(p)
    return out


# ------------------------------ 视频编码 ------------------------------

def _run_ff(args: list[str], timeout: int = 900) -> tuple[int, str]:
    return engines.run([engines.ffmpeg_bin()] + args, timeout=timeout)


def encode_clip(source: str, overlay: Path, out_mp4: Path, start: float, dur: float) -> tuple[bool, str]:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    args = [
        "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{start:.2f}", "-t", f"{dur:.2f}", "-i", source,
        "-loop", "1", "-framerate", "30", "-t", f"{dur:.2f}", "-i", str(overlay),
        "-filter_complex",
        f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30,format=yuv420p[bg];"
        f"[bg][1:v]overlay=0:0:shortest=1,format=yuv420p[v]",
        "-map", "[v]", "-map", "0:a?",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-t", f"{dur:.2f}", "-movflags", "+faststart",
        str(out_mp4),
    ]
    rc, out = _run_ff(args, timeout=900)
    return rc == 0 and out_mp4.exists(), out


def encode_slides(slides: list[Path], out_mp4: Path, per: float = 4.0) -> tuple[bool, str]:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    total = per * len(slides)
    args = ["-y", "-hide_banner", "-loglevel", "error"]
    for s in slides:
        args += ["-loop", "1", "-framerate", "30", "-t", f"{per}", "-i", str(s)]
    args += ["-f", "lavfi", "-t", f"{total}", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
    fc = ""
    labels = ""
    for i in range(len(slides)):
        fc += f"[{i}:v]scale={W}:{H},setsar=1,fps=30,format=yuv420p[v{i}];"
        labels += f"[v{i}]"
    fc += f"{labels}concat=n={len(slides)}:v=1:a=0,fade=t=in:st=0:d=0.35,fade=t=out:st={total - 0.4:.2f}:d=0.4[v]"
    args += [
        "-filter_complex", fc,
        "-map", "[v]", "-map", f"{len(slides)}:a",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "96k", "-t", f"{total}", "-movflags", "+faststart",
        str(out_mp4),
    ]
    rc, out = _run_ff(args, timeout=900)
    return rc == 0 and out_mp4.exists(), out


def _content_dir(day: str, cid: int) -> Path:
    d = paths.workspace() / "outbox" / day / f"c{cid:04d}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _rel(p: Path) -> str:
    return p.resolve().relative_to(paths.workspace().resolve()).as_posix()


def render_content(cid: int, cfg: dict | None = None) -> dict:
    """渲染一条内容（按 type 分流），返回需写回 contents 表的数据。"""
    cfg = cfg or cfgmod.load_config()
    row = db.one("SELECT * FROM contents WHERE id=?", (cid,))
    if not row:
        return {"ok": False, "error": "内容不存在"}
    cdir = _content_dir(row["day"], cid)
    content = dict(row)
    content["copy"] = db.jloads(row["copy_json"], {})
    overlay = make_overlay(content, cdir / "overlay.png")
    ctype = row["type"]
    result: dict = {"ok": True, "type_used": ctype}
    try:
        if ctype == "clip":
            srcs = materials.find_clip_sources(cfg)
            if not srcs:
                ctype = "theme"
            else:
                idx = (int(hashlib.md5(f"{row['day']}-{cid}".encode()).hexdigest()[:6], 16)) % len(srcs)
                src = srcs[idx]
                dur = 22.0
                max_start = max(0.0, float(src["duration"]) - dur - 4.0)
                h = int(hashlib.md5(f"{row['day']}-{cid}-off".encode()).hexdigest()[:6], 16)
                start = 2.0 + (h % int(max_start + 1)) if max_start > 1 else 0.0
                out = cdir / "video.mp4"
                ok, log = encode_clip(src["path"], overlay, out, start, dur)
                if not ok:
                    # 内置失败时退化为主题成片，保证当日不断供
                    ctype = "theme"
                else:
                    result.update(
                        type_used="clip",
                        video_path=_rel(out),
                        duration=dur,
                        size_kb=int(out.stat().st_size / 1024),
                        width=W,
                        height=H,
                        material_ids=[src["id"]],
                        source_note=f"切片来源：{Path(src['path']).name} @ {start:.1f}s",
                    )
                    # 封面用叠加层
                    cov = cdir / "cover.jpg"
                    Image.open(overlay).convert("RGB").save(cov, "JPEG", quality=90)
                    result["cover_path"] = _rel(cov)
        if ctype == "theme":
            slides = make_slides(content, cdir / "slides")
            out = cdir / "video.mp4"
            ok, log = encode_slides(slides, out)
            if not ok:
                return {"ok": False, "error": "主题成片编码失败：" + log[-300:]}
            cov = cdir / "cover.jpg"
            Image.open(slides[0]).convert("RGB").save(cov, "JPEG", quality=90)
            result.update(
                type_used="theme",
                video_path=_rel(out),
                cover_path=_rel(cov),
                duration=4.0 * len(slides),
                size_kb=int(out.stat().st_size / 1024),
                width=W,
                height=H,
                material_ids=[],
                source_note="主题成片（品牌图卡成片）",
            )
        if ctype == "card":
            cards = make_cards(content, cdir / "cards")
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
                source_note="小红书图文卡（3 张）",
            )
        result["type"] = result.get("type_used", ctype)
        return result
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}
