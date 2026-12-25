"""可选的 AI 配图（OpenAI 兼容 /images/generations）。未配置或失败时返回 False，由本地模板兜底。"""
from __future__ import annotations

import base64
import json
import urllib.request
from pathlib import Path


def enabled(cfg: dict) -> bool:
    v = (cfg or {}).get("visual", {})
    return bool(v.get("enabled") and v.get("api_key") and v.get("base_url"))


def generate(cfg: dict, prompt: str, out_png: Path, size: str | None = None, timeout: int = 150) -> bool:
    """调用图像生成接口把图片保存到 out_png；兼容 b64_json 与 url 两种返回。"""
    v = (cfg or {}).get("visual", {})
    if not enabled(cfg):
        return False
    base = str(v.get("base_url") or "").rstrip("/")
    url = base if base.endswith("/images/generations") else base + "/images/generations"
    payload = {
        "model": v.get("model") or "gpt-image-1",
        "prompt": prompt,
        "n": 1,
        "size": size or v.get("size") or "1024x1536",
    }
    attempts = [dict(payload, response_format="b64_json"), dict(payload)]
    for body in attempts:
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + str(v.get("api_key"))},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = json.loads(r.read().decode("utf-8"))
            item = (data.get("data") or [{}])[0]
            raw = None
            if item.get("b64_json"):
                raw = base64.b64decode(item["b64_json"])
            elif item.get("url"):
                with urllib.request.urlopen(item["url"], timeout=timeout) as rr:
                    raw = rr.read()
            if raw:
                out_png.parent.mkdir(parents=True, exist_ok=True)
                out_png.write_bytes(raw)
                return True
        except Exception:
            continue
    return False
