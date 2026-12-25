"""OpenAI 兼容的大模型调用（可选）。未配置或失败时调用方走本地模板兜底。"""
from __future__ import annotations

import json
import urllib.request


def chat(cfg: dict, system: str, user: str, timeout: int | None = None) -> str | None:
    llm = cfg.get("llm", {})
    if not llm.get("enabled") or not llm.get("api_key"):
        return None
    from . import aiguard

    allowed_ok, _why = aiguard.allowed(cfg, "llm")
    if not allowed_ok:
        return None
    model = llm.get("model") or "deepseek-chat"
    base = (llm.get("base_url") or "https://api.deepseek.com/v1").rstrip("/")
    url = base + "/chat/completions"
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": 0.6,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + llm["api_key"]},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout or llm.get("timeout") or 60) as r:
            data = json.loads(r.read().decode("utf-8"))
        aiguard.record("llm", "llm", model, 1, 0, True)
        return data["choices"][0]["message"]["content"]
    except Exception as e:  # noqa: BLE001
        aiguard.record("llm", "llm", model, 1, 0, False, f"{type(e).__name__}: {e}")
        return None


def chat_json(cfg: dict, system: str, user: str) -> dict | list | None:
    text = chat(cfg, system, user)
    if not text:
        return None
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`")
        if t.lower().startswith("json"):
            t = t[4:]
    a, b = t.find("["), t.find("{")
    start = min([x for x in (a, b) if x >= 0], default=-1)
    if start < 0:
        return None
    end = max(t.rfind("]"), t.rfind("}"))
    try:
        return json.loads(t[start : end + 1])
    except Exception:
        return None
