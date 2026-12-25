"""可选 AI 视觉生成：图像（封面底图）与动态视频（主题成片 AI 开场）。

服务商不写死：内置 5 种协议适配（OpenAI 兼容图像 / OpenAI 视频 / 火山方舟 Seedance / 可灵 / 海螺），
再加「自定义异步任务」JSON 模板，可对接任意 HTTP 生图/生视频接口。
未配置或调用失败一律返回 False，由本地模板兜底，不阻塞流水线。
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# 设置页下拉用的预设（前端也有一份，改这里时同步 app.js）
IMAGE_PRESETS = {
    "openai": {"name": "OpenAI 兼容（OpenAI / 聚合网关 / 硅基流动等）", "base_url": "https://api.openai.com/v1", "path": "/images/generations", "model": "gpt-image-1"},
    "ark": {"name": "火山方舟 · 即梦 Seedream", "base_url": "https://ark.cn-beijing.volces.com/api/v3", "path": "/images/generations", "model": "doubao-seedream-3-0-t2i-250415"},
    "custom": {"name": "自定义（完全自定义路径与解析）", "base_url": "", "path": "", "model": ""},
}
VIDEO_PRESETS = {
    "ark": {"name": "火山方舟 · 即梦 Seedance", "base_url": "https://ark.cn-beijing.volces.com/api/v3", "model": "doubao-seedance-1-0-pro-250528"},
    "kling": {"name": "可灵 Kling（AK/SK 或 API Key）", "base_url": "https://api-beijing.klingai.com", "model": "kling-v1"},
    "minimax": {"name": "海螺 MiniMax Hailuo", "base_url": "https://api.minimax.chat", "model": "MiniMax-Hailuo-02"},
    "openai": {"name": "OpenAI 视频（Sora / 兼容网关）", "base_url": "https://api.openai.com/v1", "model": "sora-2"},
    "custom": {"name": "自定义异步任务（JSON 模板，任意厂商）", "base_url": "", "model": ""},
}


# ------------------------------ 配置读取 ------------------------------

def _vis(cfg: dict | None) -> dict:
    return (cfg or {}).get("visual", {}) or {}


def _legacy(cfg: dict | None) -> dict:
    v = _vis(cfg)
    return {k: v.get(k) for k in ("enabled", "base_url", "model", "api_key", "size", "timeout") if v.get(k) is not None}


def image_cfg(cfg: dict | None) -> dict:
    v = _vis(cfg)
    if isinstance(v.get("image"), dict):
        return v["image"]
    if v.get("base_url") or v.get("api_key"):
        return {"enabled": bool(v.get("enabled")), "provider": "openai", "base_url": v.get("base_url") or "",
                "model": v.get("model") or "", "api_key": v.get("api_key") or "", "size": v.get("size") or "1024x1536",
                "path": "/images/generations", "timeout": v.get("timeout") or 150}
    return {}


def video_cfg(cfg: dict | None) -> dict:
    v = _vis(cfg)
    return v.get("video") if isinstance(v.get("video"), dict) else {}


def image_enabled(cfg: dict | None) -> bool:
    c = image_cfg(cfg)
    return bool(c.get("enabled") and c.get("base_url") and c.get("api_key") and c.get("model"))


def video_enabled(cfg: dict | None) -> bool:
    c = video_cfg(cfg)
    if not (c.get("enabled") and c.get("base_url")):
        return False
    if c.get("provider") == "custom":
        return bool(c.get("endpoint") and c.get("poll_endpoint"))
    if c.get("provider") == "kling" and c.get("access_key") and c.get("secret_key"):
        return True
    return bool(c.get("api_key") or (c.get("access_key") and c.get("secret_key")))


# 兼容旧调用：visual.enabled(cfg) 表示「任一视觉能力开启」
def enabled(cfg: dict | None) -> bool:
    return image_enabled(cfg) or video_enabled(cfg)


# ------------------------------ 通用工具 ------------------------------

def _dig(obj, path: str):
    """按 'data.task_result.videos[0].url' 或 'data[0].b64_json' 取值。"""
    if not path:
        return None
    cur = obj
    for token in re.findall(r"[^.\[\]]+|\[\d+\]", str(path)):
        if token.startswith("["):
            try:
                idx = int(token[1:-1])
            except Exception:
                return None
            if isinstance(cur, list) and -len(cur) <= idx < len(cur):
                cur = cur[idx]
            else:
                return None
        else:
            if isinstance(cur, dict):
                cur = cur.get(token)
            else:
                return None
        if cur is None:
            return None
    return cur


def _headers(cfg: dict) -> dict:
    h = {"Content-Type": "application/json"}
    if cfg.get("api_key"):
        h["Authorization"] = "Bearer " + str(cfg["api_key"])
    extra = cfg.get("headers_json") or cfg.get("headers") or ""
    if extra:
        try:
            d = json.loads(extra) if isinstance(extra, str) else extra
            if isinstance(d, dict):
                h.update({str(k): str(v) for k, v in d.items()})
        except Exception:
            pass
    return h


def _http(url: str, method: str = "GET", headers: dict | None = None, body: bytes | str | None = None, timeout: int = 90) -> tuple[int, bytes]:
    data = None
    if body is not None:
        data = body.encode("utf-8") if isinstance(body, str) else body
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        try:
            msg = e.read()[:600]
        except Exception:
            msg = b""
        return e.code, msg


def _json_or_text(raw: bytes):
    try:
        return json.loads(raw.decode("utf-8", "replace"))
    except Exception:
        return {"_raw": raw[:400].decode("utf-8", "replace")}


def _download(url: str, headers: dict | None, out_path: Path, timeout: int = 180) -> tuple[bool, str]:
    try:
        req = urllib.request.Request(url, headers=headers or {})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
        if not raw or len(raw) < 256:
            return False, "下载内容为空"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(raw)
        return True, ""
    except Exception as e:  # noqa: BLE001
        return False, f"下载失败：{e}"


# ------------------------------ 图像生成 ------------------------------

def _extract_image_value(data, response_path: str = ""):
    if response_path:
        v = _dig(data, response_path)
        if isinstance(v, str) and v:
            return v
    cands = [
        "data[0].b64_json", "data[0].url", "data[0].image_url", "data[0].image", "data[0].base64",
        "data.b64_json", "data.url", "data.image", "data[0]", "images[0].url", "images[0]", "image", "url",
        "b64_json", "output[0]", "result.url", "result", "artifacts[0].base64",
    ]
    for p in cands:
        v = _dig(data, p)
        if isinstance(v, str) and v:
            return v
        if isinstance(v, dict):
            for k in ("url", "b64_json", "base64", "image_url"):
                if isinstance(v.get(k), str) and v.get(k):
                    return v[k]
    return None


def generate(cfg: dict, prompt: str, out_png: Path, size: str | None = None, timeout: int | None = None, content_id: int = 0) -> bool:
    """调用图像生成接口把图片保存到 out_png；兼容 b64_json / url / data-uri 与自定义解析路径。"""
    c = image_cfg(cfg)
    if not (c.get("enabled") and c.get("base_url") and c.get("api_key")):
        return False
    from . import aiguard

    allowed_ok, _why = aiguard.allowed(cfg, "image")
    if not allowed_ok:
        return False
    base = str(c.get("base_url") or "").rstrip("/")
    path = str(c.get("path") or "/images/generations")
    url = base if path and base.endswith(path) else (base + path if path else base)
    payload: dict = {
        "model": c.get("model") or "gpt-image-1",
        "prompt": prompt,
        "n": 1,
        "size": size or c.get("size") or "1024x1536",
    }
    extra = c.get("extra_json") or c.get("extra") or ""
    if extra:
        try:
            d = json.loads(extra) if isinstance(extra, str) else extra
            if isinstance(d, dict):
                payload.update(d)
        except Exception:
            pass
    provider = c.get("provider") or "openai"
    attempts = [dict(payload, response_format="b64_json"), dict(payload)] if provider == "openai" else [dict(payload), dict(payload, response_format="url")]
    headers = {"Content-Type": "application/json", "Authorization": "Bearer " + str(c.get("api_key"))}
    if c.get("headers_json"):
        try:
            hd = json.loads(c["headers_json"])
            if isinstance(hd, dict):
                headers.update({str(k): str(v) for k, v in hd.items()})
        except Exception:
            pass
    to = int(timeout or c.get("timeout") or 150)
    last_err = ""
    for body in attempts:
        status, raw = _http(url, "POST", headers, json.dumps(body), timeout=to)
        if status >= 400:
            last_err = f"HTTP {status}"
            continue
        data = _json_or_text(raw)
        val = _extract_image_value(data, c.get("response_path") or "")
        if not val:
            last_err = "响应里未解析到图片"
            continue
        try:
            if isinstance(val, str) and val.startswith("http"):
                ok, msg = _download(val, None, out_png, timeout=to)
                if ok:
                    aiguard.record("image", provider, c.get("model") or "", 1, content_id, True)
                    return True
                last_err = msg
            elif isinstance(val, str):
                if val.startswith("data:") and "," in val:
                    val = val.split(",", 1)[1]
                out_png.parent.mkdir(parents=True, exist_ok=True)
                out_png.write_bytes(base64.b64decode(val))
                if out_png.exists() and out_png.stat().st_size > 512:
                    aiguard.record("image", provider, c.get("model") or "", 1, content_id, True)
                    return True
        except Exception as e:  # noqa: BLE001
            last_err = f"{type(e).__name__}: {e}"
            continue
    aiguard.record("image", provider, c.get("model") or "", 1, content_id, False, last_err or "生成失败")
    return False


# ------------------------------ 视频生成 ------------------------------

def _kling_jwt(access_key: str, secret_key: str) -> str:
    def b64(b: bytes) -> str:
        return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")

    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {"iss": access_key, "exp": now + 1800, "nbf": now - 5}
    signing = b64(json.dumps(header, separators=(",", ":")).encode()) + "." + b64(json.dumps(payload, separators=(",", ":")).encode())
    sig = hmac.new(secret_key.encode("utf-8"), signing.encode("ascii"), hashlib.sha256).digest()
    return signing + "." + b64(sig)


def _wait(fn, timeout: int, interval: float = 5.0, progress=None):
    """轮询 fn() -> (status, data)；返回 (ok, data_or_err)。fn 内部状态为 done/err 时提前返回。"""
    deadline = time.time() + max(10, int(timeout))
    last = None
    while time.time() < deadline:
        try:
            state, val = fn()
        except Exception as e:  # noqa: BLE001
            state, val = "retry", f"{type(e).__name__}: {e}"
        last = val
        if state == "done":
            return True, val
        if state == "err":
            return False, str(val)[:400]
        if progress:
            try:
                progress(str(val)[:120] if val else "")
            except Exception:
                pass
        time.sleep(interval)
    return False, f"等待超时（{timeout}s）：{str(last)[:200]}"


def _video_openai(c: dict, prompt: str, out_mp4: Path, ratio: str, duration: int, timeout: int, progress) -> tuple[bool, str]:
    base = str(c.get("base_url") or "https://api.openai.com/v1").rstrip("/")
    url = c.get("endpoint") or (base + "/videos")
    headers = _headers(c)
    headers.setdefault("OpenAI-Beta", "videos=v1")
    size = "720x1280" if "9:16" in ratio else ("1080x1920" if "16:9" in ratio else "720x1280")
    body = {"model": c.get("model") or "sora-2", "prompt": prompt, "size": size, "seconds": str(int(duration))}
    st, raw = _http(url, "POST", headers, json.dumps(body), timeout=90)
    data = _json_or_text(raw)
    if st >= 400:
        return False, f"提交失败 HTTP {st}：{str(data)[:200]}"
    tid = data.get("id") or data.get("task_id") or _dig(data, c.get("task_id_path") or "id")
    if not tid:
        return False, f"返回中没有任务 id：{str(data)[:200]}"
    poll_url = str(c.get("poll_endpoint") or (base + f"/videos/{tid}")).replace("{task_id}", str(tid))
    ok, val = _wait(lambda: _poll_openai(poll_url, headers, out_mp4, base, tid, c, progress), timeout, 6, progress)
    return ok, val


def _poll_openai(poll_url, headers, out_mp4, base, tid, c, progress):
    st, raw = _http(poll_url, "GET", headers, None, timeout=60)
    data = _json_or_text(raw)
    if st >= 400:
        return "retry", f"HTTP {st}"
    status = str(data.get("status") or data.get("state") or _dig(data, c.get("status_path") or "status") or "").lower()
    if status in ("failed", "error", "cancelled", "canceled"):
        return "err", data.get("error") or data
    if status in ("completed", "succeeded", "success", "done"):
        content_url = str(c.get("content_endpoint") or (base + f"/videos/{tid}/content")).replace("{task_id}", str(tid))
        ch = {"Authorization": headers.get("Authorization", "")}
        st2, raw2 = _http(content_url, "GET", ch, None, timeout=180)
        if st2 < 400 and len(raw2) > 256:
            out_mp4.parent.mkdir(parents=True, exist_ok=True)
            out_mp4.write_bytes(raw2)
            return "done", ""
        vurl = data.get("url") or data.get("video_url") or _dig(data, c.get("video_url_path") or "video_url")
        if isinstance(vurl, str) and vurl.startswith("http"):
            ok, err = _download(vurl, None, out_mp4)
            return ("done", "") if ok else ("err", err)
        return "err", f"找不到视频内容：{str(data)[:200]}"
    return "retry", f"视频生成中（{status or 'queued'}）"


def _video_ark(c: dict, prompt: str, out_mp4: Path, ratio: str, duration: int, timeout: int, progress) -> tuple[bool, str]:
    base = str(c.get("base_url") or "https://ark.cn-beijing.volces.com/api/v3").rstrip("/")
    url = c.get("endpoint") or (base + "/contents/generations/tasks")
    headers = _headers(c)
    body: dict = {
        "model": c.get("model") or "doubao-seedance-1-0-pro-250528",
        "content": [{"type": "text", "text": prompt}],
        "ratio": ratio,
        "duration": int(duration),
        "resolution": c.get("resolution") or "720p",
    }
    extra = c.get("extra_json") or ""
    if extra:
        try:
            d = json.loads(extra) if isinstance(extra, str) else extra
            if isinstance(d, dict):
                body.update(d)
        except Exception:
            pass
    st, raw = _http(url, "POST", headers, json.dumps(body), timeout=90)
    data = _json_or_text(raw)
    if st >= 400:
        return False, f"提交失败 HTTP {st}：{str(data)[:200]}"
    tid = data.get("id") or data.get("task_id") or _dig(data, c.get("task_id_path") or "id")
    if not tid:
        return False, f"返回中没有任务 id：{str(data)[:200]}"
    poll_url = str(c.get("poll_endpoint") or (url + "/{task_id}")).replace("{task_id}", str(tid))
    return _wait(lambda: _poll_ark(poll_url, headers, out_mp4, c), timeout, 6, progress)


def _poll_ark(poll_url, headers, out_mp4, c):
    st, raw = _http(poll_url, "GET", headers, None, timeout=60)
    data = _json_or_text(raw)
    if st >= 400:
        return "retry", f"HTTP {st}"
    status = str(data.get("status") or _dig(data, c.get("status_path") or "status") or "").lower()
    if status in ("failed", "error", "cancelled", "canceled"):
        return "err", data.get("error") or data
    if status in ("succeeded", "success", "completed", "done"):
        vurl = _dig(data, c.get("video_url_path") or "content.video_url") or data.get("video_url")
        if isinstance(vurl, str) and vurl.startswith("http"):
            ok, err = _download(vurl, None, out_mp4)
            return ("done", "") if ok else ("err", err)
        return "err", f"找不到 video_url：{str(data)[:200]}"
    return "retry", f"视频生成中（{status or 'queued'}）"


def _video_kling(c: dict, prompt: str, out_mp4: Path, ratio: str, duration: int, timeout: int, progress) -> tuple[bool, str]:
    base = str(c.get("base_url") or "https://api-beijing.klingai.com").rstrip("/")
    url = c.get("endpoint") or (base + "/v1/videos/text2video")
    headers = {"Content-Type": "application/json"}
    if c.get("access_key") and c.get("secret_key"):
        headers["Authorization"] = "Bearer " + _kling_jwt(str(c["access_key"]), str(c["secret_key"]))
    elif c.get("api_key"):
        headers["Authorization"] = "Bearer " + str(c["api_key"])
    if c.get("headers_json"):
        try:
            hd = json.loads(c["headers_json"])
            if isinstance(hd, dict):
                headers.update({str(k): str(v) for k, v in hd.items()})
        except Exception:
            pass
    body = {
        "model": c.get("model") or "kling-v1",
        "prompt": prompt,
        "negative_prompt": c.get("negative_prompt") or "",
        "cfg_scale": 0.5,
        "mode": c.get("mode") or "std",
        "duration": str(int(duration)),
        "aspect_ratio": ratio,
    }
    st, raw = _http(url, "POST", headers, json.dumps(body), timeout=90)
    data = _json_or_text(raw)
    if st >= 400:
        return False, f"提交失败 HTTP {st}：{str(data)[:200]}"
    tid = _dig(data, "data.task_id") or data.get("task_id") or _dig(data, c.get("task_id_path") or "")
    if not tid:
        return False, f"返回中没有 task_id：{str(data)[:200]}"
    poll_url = str(c.get("poll_endpoint") or (url + "/{task_id}")).replace("{task_id}", str(tid))
    return _wait(lambda: _poll_kling(poll_url, headers, out_mp4, c), timeout, 6, progress)


def _poll_kling(poll_url, headers, out_mp4, c):
    st, raw = _http(poll_url, "GET", headers, None, timeout=60)
    data = _json_or_text(raw)
    if st >= 400:
        return "retry", f"HTTP {st}"
    status = str(_dig(data, c.get("status_path") or "data.task_status") or "").lower()
    if status in ("failed", "error"):
        return "err", _dig(data, "data.task_status_msg") or data
    if status in ("succeed", "succeeded", "success", "completed", "done"):
        vurl = _dig(data, c.get("video_url_path") or "data.task_result.videos[0].url")
        if isinstance(vurl, str) and vurl.startswith("http"):
            ok, err = _download(vurl, None, out_mp4)
            return ("done", "") if ok else ("err", err)
        return "err", f"找不到视频地址：{str(data)[:200]}"
    return "retry", f"视频生成中（{status or 'queued'}）"


def _video_minimax(c: dict, prompt: str, out_mp4: Path, ratio: str, duration: int, timeout: int, progress) -> tuple[bool, str]:
    base = str(c.get("base_url") or "https://api.minimax.chat").rstrip("/")
    gid = str(c.get("group_id") or "")
    q = f"?GroupId={urllib.parse.quote(gid)}" if gid else ""
    url = c.get("endpoint") or (base + f"/v1/video_generation{q}")
    headers = _headers(c)
    body: dict = {"model": c.get("model") or "MiniMax-Hailuo-02", "prompt": prompt, "duration": int(duration)}
    if "hailuo-02" in str(body["model"]).lower() or "hailuo" in str(body["model"]).lower():
        body["resolution"] = c.get("resolution") or "768P"
    st, raw = _http(url, "POST", headers, json.dumps(body), timeout=90)
    data = _json_or_text(raw)
    if st >= 400:
        return False, f"提交失败 HTTP {st}：{str(data)[:200]}"
    tid = data.get("task_id") or data.get("id") or _dig(data, "data.task_id")
    if not tid:
        return False, f"返回中没有 task_id：{str(data)[:200]}"
    poll_url = str(c.get("poll_endpoint") or (base + "/v1/query/video_generation?task_id={task_id}")).replace("{task_id}", str(tid))
    return _wait(lambda: _poll_minimax(poll_url, headers, out_mp4, base, c), timeout, 6, progress)


def _poll_minimax(poll_url, headers, out_mp4, base, c):
    st, raw = _http(poll_url, "GET", headers, None, timeout=60)
    data = _json_or_text(raw)
    if st >= 400:
        return "retry", f"HTTP {st}"
    status = str(data.get("status") or _dig(data, "data.status") or "").lower()
    if status in ("fail", "failed", "error"):
        return "err", data.get("error") or data
    if status in ("success", "succeeded", "completed"):
        file_id = data.get("file_id") or _dig(data, "data.file_id")
        durl = _dig(data, c.get("video_url_path") or "") if c.get("video_url_path") else None
        if not durl and file_id:
            st2, raw2 = _http(base + f"/v1/files/retrieve?file_id={urllib.parse.quote(str(file_id))}", "GET", headers, None, timeout=60)
            d2 = _json_or_text(raw2)
            durl = _dig(d2, "file.download_url") or _dig(d2, "data.file.download_url")
        if isinstance(durl, str) and durl.startswith("http"):
            ok, err = _download(durl, None, out_mp4)
            return ("done", "") if ok else ("err", err)
        return "err", f"找不到下载地址：{str(data)[:200]}"
    return "retry", f"视频生成中（{status or 'queued'}）"


def _render_template(tpl: str, vals: dict) -> str:
    out = str(tpl)
    for k, v in vals.items():
        if k == "prompt" or k == "model":
            safe = json.dumps(str(v), ensure_ascii=False)[1:-1]
        else:
            safe = str(v)
        out = out.replace("{" + k + "}", safe)
    return out


def _video_custom(c: dict, prompt: str, out_mp4: Path, ratio: str, duration: int, timeout: int, progress) -> tuple[bool, str]:
    url = c.get("endpoint") or ""
    poll_tpl = c.get("poll_endpoint") or ""
    if not url or not poll_tpl:
        return False, "自定义视频接口需要填「提交地址」与「查询地址」"
    headers = _headers(c)
    vals = {"prompt": prompt, "model": c.get("model") or "", "duration": duration, "ratio": ratio, "image": c.get("image_url") or ""}
    tpl = c.get("request_template") or ""
    if tpl:
        body_str = _render_template(tpl, vals)
        try:
            json.loads(body_str)
        except Exception as e:  # noqa: BLE001
            return False, f"请求模板不是合法 JSON：{e}"
    else:
        body_str = json.dumps({"model": c.get("model") or "", "prompt": prompt, "duration": duration, "ratio": ratio}, ensure_ascii=False)
    st, raw = _http(url, "POST", headers, body_str, timeout=90)
    data = _json_or_text(raw)
    if st >= 400:
        return False, f"提交失败 HTTP {st}：{str(data)[:200]}"
    tid = _dig(data, c.get("task_id_path") or "id") or data.get("task_id") if isinstance(data, dict) else None
    if not tid:
        return False, f"返回中没有任务 id（task_id_path={c.get('task_id_path') or 'id'}）：{str(data)[:200]}"
    poll_url = poll_tpl.replace("{task_id}", str(tid))
    success = [x.strip().lower() for x in str(c.get("success_values") or "succeeded,success,completed,done").split(",") if x.strip()]
    fail = [x.strip().lower() for x in str(c.get("fail_values") or "failed,fail,error,cancelled,canceled").split(",") if x.strip()]

    def poll():
        st2, raw2 = _http(poll_url, "GET", headers, None, timeout=60)
        d = _json_or_text(raw2)
        if st2 >= 400:
            return "retry", f"HTTP {st2}"
        status = str(_dig(d, c.get("status_path") or "status") or "").lower()
        if status in fail:
            return "err", d
        if status in success or (not status and _dig(d, c.get("video_url_path") or "video_url")):
            vpath = c.get("video_url_path") or "video_url"
            if vpath == ":content":
                st3, raw3 = _http(poll_url.rstrip("/") + "/content", "GET", {k: v for k, v in headers.items() if k.lower() != "content-type"}, None, timeout=180)
                if st3 < 400 and len(raw3) > 256:
                    out_mp4.parent.mkdir(parents=True, exist_ok=True)
                    out_mp4.write_bytes(raw3)
                    return "done", ""
                return "err", f"内容下载失败 HTTP {st3}"
            vurl = _dig(d, vpath)
            if isinstance(vurl, str) and vurl.startswith("http"):
                ok, err = _download(vurl, None, out_mp4)
                return ("done", "") if ok else ("err", err)
            return "err", f"找不到视频地址（video_url_path={vpath}）：{str(d)[:200]}"
        return "retry", f"视频生成中（{status or 'queued'}）"

    return _wait(poll, timeout, 6, progress)


def generate_video(cfg: dict, prompt: str, out_mp4: Path, ratio: str | None = None, duration: int | None = None,
                   timeout: int | None = None, progress=None, content_id: int = 0) -> tuple[bool, str]:
    """调用视频生成接口把 mp4 保存到 out_mp4。返回 (ok, 说明)。"""
    c = video_cfg(cfg)
    if not video_enabled(cfg):
        return False, "未配置视频生成"
    from . import aiguard

    allowed_ok, why = aiguard.allowed(cfg, "video")
    if not allowed_ok:
        return False, why
    ratio = ratio or str(c.get("ratio") or "9:16")
    try:
        dur = int(duration or c.get("duration") or 5)
    except Exception:
        dur = 5
    dur = max(2, min(20, dur))
    to = int(timeout or c.get("timeout") or 600)
    prov = str(c.get("provider") or "custom")
    ok, msg = False, ""
    try:
        if prov == "ark":
            ok, msg = _video_ark(c, prompt, out_mp4, ratio, dur, to, progress)
        elif prov == "kling":
            ok, msg = _video_kling(c, prompt, out_mp4, ratio, dur, to, progress)
        elif prov == "minimax":
            ok, msg = _video_minimax(c, prompt, out_mp4, ratio, dur, to, progress)
        elif prov == "openai":
            ok, msg = _video_openai(c, prompt, out_mp4, ratio, dur, to, progress)
        else:
            ok, msg = _video_custom(c, prompt, out_mp4, ratio, dur, to, progress)
    except Exception as e:  # noqa: BLE001
        ok, msg = False, f"{type(e).__name__}: {e}"
    ok = bool(ok and out_mp4.exists() and out_mp4.stat().st_size > 1024)
    aiguard.record("video", prov, c.get("model") or "", 1, content_id, ok, "" if ok else f"{dur}s {msg}"[:160])
    return ok, msg
