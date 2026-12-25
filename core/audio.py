"""配乐与旁白：本地合成 BGM（不依赖任何素材与授权），可选 TTS 旁白（OpenAI 兼容 /audio/speech）。

所有成片都必须带音轨：主题成片用配乐 + 可选旁白；素材切片若原片无音轨则补配乐。
"""
from __future__ import annotations

import array
import hashlib
import json
import math
import random
import re
import urllib.request
import wave
from pathlib import Path

SR = 44100

# 四套和声走向，对应四套视觉风格的「气质」
PROGRESSIONS = [
    # (root_midi, [triad intervals])
    [(45, [0, 3, 7]), (41, [0, 4, 7]), (48, [0, 4, 7]), (43, [0, 4, 7])],  # Am  F  C  G
    [(48, [0, 4, 7]), (45, [0, 3, 7]), (41, [0, 4, 7]), (43, [0, 4, 7])],  # C  Am F  G
    [(50, [0, 3, 7]), (45, [0, 3, 7]), (43, [0, 4, 7]), (40, [0, 4, 7])],  # Dm Am G  E
    [(43, [0, 4, 7]), (48, [0, 4, 7]), (40, [0, 4, 7]), (45, [0, 3, 7])],  # G  C  E  Am
]

_TWO_PI = 2.0 * math.pi


def _freq(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def _envelope(n: int, attack: float, release: float, hold: float | None = None) -> list[float]:
    """梯形包络：attack 秒淡入，结尾 release 秒淡出。"""
    a = max(1, int(attack * SR))
    r = max(1, int(release * SR))
    env = [1.0] * n
    for i in range(min(a, n)):
        env[i] = i / a
    for i in range(min(r, n)):
        env[n - 1 - i] *= i / r
    return env


def _add_tone(acc: list[float], start: float, dur: float, freq: float, amp: float, attack: float, release: float,
              harmonic: float = 0.0, decay: float = 0.0, phase0: float = 0.0) -> None:
    """把一个正弦音叠加进 acc。decay>0 表示拨弦式指数衰减。"""
    n_total = len(acc)
    s0 = int(start * SR)
    if s0 >= n_total:
        return
    n = min(int(dur * SR), n_total - s0)
    if n <= 0:
        return
    a = max(1, int(attack * SR))
    r = max(1, int(release * SR))
    w = _TWO_PI * freq / SR
    ph = phase0
    two_amp = amp * harmonic
    for i in range(n):
        e = 1.0
        if i < a:
            e = i / a
        if i > n - r:
            e = min(e, (n - i) / r)
        if decay > 0:
            e *= math.exp(-decay * i / SR)
        val = math.sin(ph)
        if harmonic:
            val = val + harmonic * math.sin(ph * 2.0)
        acc[s0 + i] += amp * e * val
        ph += w


def _add_noise_hat(acc: list[float], start: float, amp: float, rng: random.Random) -> None:
    """很轻的沙锤声，让节奏有呼吸。"""
    s0 = int(start * SR)
    n = int(0.045 * SR)
    if s0 + n > len(acc):
        return
    prev = 0.0
    for i in range(n):
        v = rng.uniform(-1.0, 1.0)
        hp = v - prev
        prev = v
        e = math.exp(-90.0 * i / SR)
        acc[s0 + i] += amp * hp * e


def _write_stereo_wav(path: Path, mono: list[float], total: float, width: float = 0.006) -> None:
    n = int(total * SR)
    d = max(1, int(width * SR))
    out = array.array("h")
    peak = 0.0
    for v in mono:
        av = abs(v)
        if av > peak:
            peak = av
    gain = (0.62 / peak) if peak > 0 else 1.0
    fade_in = int(0.8 * SR)
    fade_out = int(1.4 * SR)
    for i in range(n):
        a = mono[i] if i < len(mono) else 0.0
        b = mono[i - d] if i >= d else 0.0
        e = 1.0
        if i < fade_in:
            e = i / fade_in
        if i > n - fade_out:
            e = min(e, (n - i) / fade_out)
        l = max(-1.0, min(1.0, a * 1.0 * gain * e))
        r = max(-1.0, min(1.0, (a * 0.72 + b * 0.32) * gain * e * 1.08))
        out.append(int(l * 30000))
        out.append(int(r * 30000))
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(out.tobytes())


def make_bgm(out_wav: Path, duration: float, seed: str = "", mood: int = 0) -> Path:
    """合成一段与视频等长的轻氛围配乐（纯 Python，无版权/授权问题）。"""
    duration = max(3.0, float(duration))
    n = int(duration * SR)
    acc = [0.0] * n
    prog = PROGRESSIONS[int(mood) % len(PROGRESSIONS)]
    rng = random.Random(hashlib.md5(f"bgm|{seed}|{mood}".encode("utf-8")).hexdigest())
    bar = 4.0  # 每 4 秒一个和弦（约 60bpm 的 4 拍）
    n_bars = int(math.ceil(duration / bar))
    # 1) 铺底和弦 pad（前后各留 1 秒重叠，衔接自然）
    for bi in range(n_bars):
        root, triad = prog[bi % len(prog)]
        start = bi * bar
        for k, iv in enumerate(triad):
            f = _freq(root + 12 + iv)
            _add_tone(acc, max(0.0, start - 0.55), bar + 1.3, f, 0.085 + 0.012 * (k == 0), 0.9, 1.2, harmonic=0.12)
            _add_tone(acc, max(0.0, start - 0.25), bar + 1.0, f * 1.004, 0.045, 0.7, 1.0)
        # 低音
        fb = _freq(root - 12 if root - 12 >= 28 else root)
        _add_tone(acc, start, 1.85, fb, 0.20, 0.06, 0.5, harmonic=0.25)
        _add_tone(acc, start + 2.0, 1.85, fb, 0.15, 0.08, 0.6)
    # 2) 拨弦分解和弦（五声音阶内，按种子轮换）
    scale_steps = [0, 3, 4, 7, 9, 12, 15, 16]
    t = 0.0
    step_i = 0
    while t < duration - 0.2:
        root, triad = prog[int(t // bar) % len(prog)]
        if step_i % 8 in (0, 4):
            # 小节重拍让位给低音，轻一点
            amp = 0.032
        else:
            amp = 0.055 + rng.uniform(-0.01, 0.012)
        deg = scale_steps[(step_i + rng.randint(0, 2)) % len(scale_steps)]
        f = _freq(root + 12 + deg)
        _add_tone(acc, t, 0.85, f, amp, 0.012, 0.35, harmonic=0.35, decay=3.4)
        # 稍微错开的和声尾音
        if step_i % 4 == 2:
            _add_tone(acc, t + 0.125, 0.7, f * 1.5, amp * 0.5, 0.01, 0.3, harmonic=0.2, decay=4.2)
        t += 0.5
        step_i += 1
    # 3) 轻沙锤
    t = 0.25
    while t < duration - 0.3:
        _add_noise_hat(acc, t, 0.018 + rng.uniform(0, 0.006), rng)
        t += 0.5
    _write_stereo_wav(out_wav, acc, duration)
    return out_wav


# ------------------------------ 旁白（可选） ------------------------------

def narration_text(script: str, max_chars: int = 140) -> str:
    """从镜头脚本里提取可直接朗读的旁白文案（去掉时间码与【】标记）。"""
    parts: list[str] = []
    for raw in str(script or "").splitlines():
        line = raw.strip()
        if not line or line.startswith("【"):
            continue
        line = re.sub(r"^\d+\s*[–\-—]\s*\d+\s*s\s*", "", line)
        for prefix in ("钩子：", "钩子:", "要点①：", "要点②：", "要点③：", "要点①:", "要点②:", "要点③:", "收尾："):
            if line.startswith(prefix):
                line = line[len(prefix):]
                break
        if line:
            parts.append(line.strip().rstrip("。；;"))
    text = "。".join(parts)
    text = re.sub(r"[#*`「」『』\-—|｜]", "", text)
    text = re.sub(r"\s+", "", text)
    if len(text) > max_chars:
        cut = text[:max_chars]
        for sep in ("。", "，", "；", ","):
            idx = cut.rfind(sep)
            if idx >= max_chars * 0.6:
                cut = cut[:idx]
                break
        text = cut
    if text and not text.endswith("。"):
        text += "。"
    return text


def tts_enabled(cfg: dict | None) -> bool:
    t = (cfg or {}).get("tts", {}) or {}
    return bool(t.get("enabled") and t.get("base_url") and t.get("api_key"))


def _clean_text(text: str) -> str:
    t = re.sub(r"[#*`「」『』]", "", str(text or ""))
    return re.sub(r"\s+", "", t).strip()


def script_lines(script: str) -> dict:
    """把镜头脚本拆成旁白句：钩子 / 三个要点 / 收尾（去时间码与标签）。"""
    out = {"hook": "", "points": ["", "", ""], "cta": ""}
    pi = 0
    for raw in str(script or "").splitlines():
        line = raw.strip()
        if not line or line.startswith("【"):
            continue
        line = re.sub(r"^\d+\s*[–\-—]\s*\d+\s*s\s*", "", line)
        label = ""
        for pref in ("钩子：", "钩子:", "要点①：", "要点①:", "要点②：", "要点②:", "要点③：", "要点③:", "收尾：", "收尾:"):
            if line.startswith(pref):
                label, line = pref.rstrip(":："), line[len(pref):]
                break
        text = line.strip().rstrip("。；;")
        if not text:
            continue
        if label == "钩子":
            out["hook"] = text
        elif label.startswith("要点"):
            if pi < 3:
                out["points"][pi] = text
            pi += 1
        elif label == "收尾":
            out["cta"] = text
    return out


def synth_voice(cfg: dict, text: str, out_mp3: Path, timeout: int = 180, content_id: int = 0) -> bool:
    """调用 OpenAI 兼容的 /audio/speech 合成一句旁白；失败返回 False。受 AI 成本护栏约束。"""
    t = (cfg or {}).get("tts", {}) or {}
    text = _clean_text(text)
    if not tts_enabled(cfg) or not text:
        return False
    from . import aiguard

    ok_allow, _why = aiguard.allowed(cfg, "tts")
    if not ok_allow:
        return False
    model = t.get("model") or "tts-1"
    base = str(t.get("base_url") or "").rstrip("/")
    path = str(t.get("path") or "/audio/speech")
    url = base if base.endswith("/audio/speech") or "/audio/" in base else base + (path if path.startswith("/") else "/" + path)
    body = {
        "model": model,
        "input": str(text),
        "voice": t.get("voice") or "alloy",
        "response_format": "mp3",
    }
    try:
        if t.get("speed"):
            body["speed"] = max(0.5, min(2.0, float(t["speed"])))
    except Exception:
        pass
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + str(t.get("api_key"))},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
        ok = bool(raw and len(raw) >= 512)
        if ok:
            out_mp3.parent.mkdir(parents=True, exist_ok=True)
            out_mp3.write_bytes(raw)
        aiguard.record("tts", "tts", model, 1, content_id, ok, "" if ok else "返回音频过短")
        return ok
    except Exception as e:  # noqa: BLE001
        aiguard.record("tts", "tts", model, 1, content_id, False, f"{type(e).__name__}: {e}"[:160])
        return False


def synthesize_line(cfg: dict, text: str, out_mp3: Path, content_id: int = 0) -> dict:
    """合成单句旁白并测出时长；未启用/失败/超限时 path=None。"""
    info = {"path": None, "duration": 0.0, "text": _clean_text(text), "ok": False}
    if not info["text"] or not tts_enabled(cfg):
        return info
    if not synth_voice(cfg, info["text"], out_mp3, content_id=content_id):
        return info
    info["path"] = str(out_mp3)
    info["ok"] = True
    try:
        from . import engines

        p = engines.probe(str(out_mp3))
        info["duration"] = float(p.get("duration") or 0)
    except Exception:
        info["duration"] = 0.0
    return info


def prepare_voice(cfg: dict, content: dict, out_dir: Path) -> dict:
    """（整段旁白，兼容旧调用）尝试生成旁白；未配置/失败时 path 为 None。"""
    text = narration_text(content.get("script") or "")
    info = {"path": None, "duration": 0.0, "text": text, "ok": False}
    if not text:
        return info
    out_mp3 = out_dir / "voice.mp3"
    if not synth_voice(cfg, text, out_mp3, content_id=int(content.get("id") or 0)):
        return info
    info["path"] = str(out_mp3)
    info["ok"] = True
    try:
        from . import engines

        p = engines.probe(str(out_mp3))
        info["duration"] = float(p.get("duration") or 0)
    except Exception:
        info["duration"] = 0.0
    return info


def build_voice_track(slots: list[dict], out_dir: Path) -> Path | None:
    """按每页时长把逐句旁白排成一条完整音轨（每句延后 320ms 起读，空页自动补静音）。

    slots: [{"path": mp3 或 "", "dur": 该页停留秒数}, ...]；返回 m4a 路径；无任何旁白时返回 None。
    """
    has_voice = any(s.get("path") and Path(str(s.get("path"))).exists() for s in slots)
    if not has_voice or not slots:
        return None
    from . import engines

    ff = engines.ffmpeg_bin()
    out = out_dir / "voice_track.m4a"
    args = [ff, "-y", "-hide_banner", "-loglevel", "error"]
    fc = ""
    labels = ""
    idx = 0
    for i, s in enumerate(slots):
        dur = max(0.4, float(s.get("dur") or 0.0))
        vp = str(s.get("path") or "")
        if vp and Path(vp).exists():
            args += ["-i", vp]
            fc += f"[{idx}:a]aresample=44100,aformat=channel_layouts=stereo,adelay=320|320,apad,atrim=0:{dur:.3f}[a{i}];"
        else:
            args += ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=44100:cl=stereo"]
            fc += f"[{idx}:a]atrim=0:{dur:.3f}[a{i}];"
        labels += f"[a{i}]"
        idx += 1
    fc += f"{labels}concat=n={len(slots)}:v=0:a=1[a]"
    args += ["-filter_complex", fc, "-map", "[a]", "-c:a", "aac", "-b:a", "160k", str(out)]
    rc, _log = engines.run(args, timeout=300)
    if rc == 0 and out.exists() and out.stat().st_size > 2000:
        return out
    return None


def mix_voice_and_bgm(voice_path: str, bgm_wav: Path, out_dir: Path, total: float, delay_ms: int = 350) -> Path:
    """把旁白与配乐混成最终音轨（配乐压低，旁白可整体延后 delay_ms；delay_ms=0 表示旁白已逐句对齐）。失败返回 bgm_wav。"""
    if not voice_path or not Path(voice_path).exists():
        return bgm_wav
    out = out_dir / "audio.m4a"
    try:
        from . import engines

        ff = engines.ffmpeg_bin()
        vo = "[1:a]aresample=44100,volume=1.18"
        if delay_ms and int(delay_ms) > 0:
            vo += f",adelay={int(delay_ms)}|{int(delay_ms)}"
        vo += "[vo];"
        fc = (
            f"[0:a]volume=0.40[bg];"
            + vo
            + "[bg][vo]amix=inputs=2:duration=first:normalize=0,"
            f"afade=t=out:st={max(0.1, total - 1.0):.2f}:d=1.0[a]"
        )
        rc, log = engines.run(
            [ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(bgm_wav), "-i", str(voice_path),
             "-filter_complex", fc, "-map", "[a]", "-c:a", "aac", "-b:a", "128k", "-t", f"{total:.2f}", str(out)],
            timeout=180,
        )
        if rc == 0 and out.exists() and out.stat().st_size > 2000:
            return out
    except Exception:
        pass
    return bgm_wav


def fmt_srt_time(sec: float) -> str:
    sec = max(0.0, float(sec))
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(path: Path, cues: list[tuple[float, float, str]]) -> Path | None:
    """写 SRT 字幕（cues: [(起, 止, 文本), ...]），失败返回 None。"""
    try:
        lines: list[str] = []
        for i, (a, b, text) in enumerate(cues, 1):
            if not str(text or "").strip() or b <= a:
                continue
            lines += [str(i), f"{fmt_srt_time(a)} --> {fmt_srt_time(b)}", str(text).strip(), ""]
        if not lines:
            return None
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines), encoding="utf-8")
        return path
    except Exception:
        return None
