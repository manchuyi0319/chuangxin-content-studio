"""外部引擎（FFmpeg / AutoClip / MoneyPrinterTurbo / 麦田）探测与通用调用。"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from . import paths


def ffmpeg_bin(cfg: dict | None = None) -> str:
    if cfg:
        p = cfg.get("engines", {}).get("ffmpeg") or ""
        if p and Path(p).exists():
            return p
    try:
        import imageio_ffmpeg  # type: ignore

        p = imageio_ffmpeg.get_ffmpeg_exe()
        if p and Path(p).exists():
            return p
    except Exception:
        pass
    local = paths.app_root() / "engine" / "ffmpeg" / "bin" / "ffmpeg.exe"
    if local.exists():
        return str(local)
    w = shutil.which("ffmpeg")
    return w or "ffmpeg"


def run(cmd: list[str], timeout: int = 900, cwd: str | None = None, env: dict | None = None) -> tuple[int, str]:
    """执行外部命令，返回 (returncode, 合并输出尾部)。"""
    flags = 0
    if os.name == "nt":
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        p = subprocess.run(
            cmd,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            creationflags=flags,
            env=env,
        )
        out = p.stdout.decode("utf-8", "replace")
        return p.returncode, out[-4000:]
    except subprocess.TimeoutExpired:
        return 124, f"命令超时（>{timeout}s）"
    except Exception as e:  # noqa: BLE001
        return 127, f"{type(e).__name__}: {e}"


def probe(path: str) -> dict:
    """用 ffmpeg -i 解析时长与分辨率（不依赖 ffprobe）。"""
    info = {"duration": 0.0, "width": 0, "height": 0, "has_audio": False, "ok": False}
    if not path or not Path(path).exists():
        return info
    rc, out = run([ffmpeg_bin(), "-hide_banner", "-i", path], timeout=30)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", out)
    if m:
        info["duration"] = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
        info["ok"] = True
    v = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", out)
    if v:
        info["width"], info["height"] = int(v.group(1)), int(v.group(2))
    info["has_audio"] = "Audio:" in out
    return info


def node_bin(cfg: dict | None = None) -> str:
    """Node 运行时：配置 engines.node → 随程序内置的 runtime/node/node.exe → 系统 PATH。"""
    if cfg:
        p = (cfg.get("engines", {}) or {}).get("node") or ""
        if p and Path(p).exists():
            return p
    for cand in (paths.app_root() / "runtime" / "node" / "node.exe", paths.app_root() / "runtime" / "node" / "node"):
        if cand.exists():
            return str(cand)
    return shutil.which("node") or ""


def node_version(bin_path: str = "") -> str:
    p = bin_path or node_bin()
    if not p:
        return ""
    rc, out = run([p, "-v"], timeout=10)
    return out.strip().splitlines()[-1].strip() if rc == 0 and out.strip() else ""


def node_is_bundled(bin_path: str = "") -> bool:
    p = bin_path or node_bin()
    try:
        return bool(p) and (paths.app_root() / "runtime" / "node").resolve() in Path(p).resolve().parents
    except Exception:
        return False


def _venv_python(engine_dir: Path) -> str | None:
    for name in (".venv", "venv"):
        for exe in ("Scripts/python.exe", "bin/python"):
            p = engine_dir / name / exe
            if p.exists():
                return str(p)
    return None


def engine_status(cfg: dict) -> list[dict]:
    """三件套 + FFmpeg 的接入状态，用于设置页与流水线选择实现。"""
    eng = cfg.get("engines", {})
    root = paths.app_root() / "engine"
    out: list[dict] = []

    # FFmpeg
    ff = ffmpeg_bin(cfg)
    out.append(
        {
            "key": "ffmpeg",
            "name": "FFmpeg",
            "path": ff,
            "cloned": Path(ff).exists(),
            "ready": Path(ff).exists(),
            "note": "内置编码 · 字幕/角标/裁剪" if Path(ff).exists() else "未找到 ffmpeg",
            "mode": "内置",
            "repo": "",
        }
    )

    # AutoClip（切片）
    ac_dir = Path(eng.get("autoclip") or (root / "autoclip"))
    ac_venv = _venv_python(ac_dir) if ac_dir.exists() else None
    ac_ready = bool(ac_venv and (ac_dir / "backend" / "cli.py").exists())
    out.append(
        {
            "key": "autoclip",
            "name": "AutoClip",
            "path": str(ac_dir).replace("\\", "/"),
            "cloned": (ac_dir / "backend" / "cli.py").exists(),
            "ready": ac_ready,
            "note": "已接入 · 高光切片引擎" if ac_ready else "源码已就绪 · 依赖未装（当前用内置 FFmpeg 切片兜底）",
            "mode": "开源" if ac_ready else "兜底",
            "repo": "github.com/zhouxiaoka/autoclip",
        }
    )

    # MoneyPrinterTurbo（主题成片）
    mpt_dir = Path(eng.get("mpt") or (root / "mpt"))
    mpt_venv = _venv_python(mpt_dir) if mpt_dir.exists() else None
    mpt_ready = bool(mpt_venv and (mpt_dir / "cli.py").exists())
    out.append(
        {
            "key": "mpt",
            "name": "MoneyPrinterTurbo",
            "path": str(mpt_dir).replace("\\", "/"),
            "cloned": (mpt_dir / "cli.py").exists(),
            "ready": mpt_ready,
            "note": "已接入 · 主题成片引擎" if mpt_ready else "源码已就绪 · 依赖未装（当前用内置品牌图卡成片兜底）",
            "mode": "开源" if mpt_ready else "兜底",
            "repo": "github.com/harry0703/MoneyPrinterTurbo",
        }
    )

    # 麦田（只读数据）
    mt_dir = Path(eng.get("maitian") or (root / "maitian"))
    mt_cfg = mt_dir / "config.json"
    mt_node = node_bin(cfg)
    mt_plugin = (mt_dir / "plugin" / "lib" / "publish.js").exists()
    mt_ready = bool((mt_dir / "src" / "hub.mjs").exists() and mt_cfg.exists() and mt_node)
    if mt_ready:
        mt_note = "已接入 · 只读采集数据" + (" · 发布助手已内置" if mt_plugin else "")
    elif not (mt_dir / "src" / "hub.mjs").exists():
        mt_note = "未找到 engine/maitian（当前用 CSV 导入兜底）"
    elif not mt_node:
        mt_note = "缺少 Node 运行时（当前用 CSV 导入兜底）"
    else:
        mt_note = "源码就绪 · 首次启动会自动生成配置（当前用 CSV 导入兜底）"
    out.append(
        {
            "key": "maitian",
            "name": "麦田（只读采集）",
            "path": str(mt_dir).replace("\\", "/"),
            "cloned": (mt_dir / "src" / "hub.mjs").exists(),
            "ready": mt_ready,
            "note": mt_note,
            "mode": "开源" if mt_ready else "兜底",
            "repo": "github.com/CzzzzzzJ/mdldm-maitian",
        }
    )
    return out


def engine_map(cfg: dict) -> dict[str, dict]:
    return {e["key"]: e for e in engine_status(cfg)}


# ---------- 适配器：MQ 环境就绪才会调用开源 CLI，否则由 render.py 走内置兜底 ----------

def autoclip_generate(cfg: dict, source: str, out_dir: str, max_clips: int = 1, timeout: int = 1800) -> dict | None:
    """调用 AutoClip CLI 做长视频高光切片；未就绪返回 None。"""
    st = engine_map(cfg).get("autoclip", {})
    if not st.get("ready"):
        return None
    py = _venv_python(Path(st["path"]))
    if not py:
        return None
    rc, out = run(
        [py, "-m", "backend.cli", "produce", source, "--json", "--out", out_dir],
        timeout=timeout,
        cwd=st["path"],
    )
    if rc != 0:
        return {"error": out[-800:]}
    return {"ok": True, "raw": out[-800:]}


def mpt_generate(cfg: dict, subject: str, out_dir: str, timeout: int = 1800) -> dict | None:
    """调用 MoneyPrinterTurbo CLI 生成主题成片；未就绪返回 None。"""
    st = engine_map(cfg).get("mpt", {})
    if not st.get("ready"):
        return None
    py = _venv_python(Path(st["path"]))
    if not py:
        return None
    rc, out = run(
        [py, "-m", "cli", "--subject", subject, "--output", out_dir],
        timeout=timeout,
        cwd=st["path"],
    )
    if rc != 0:
        return {"error": out[-800:]}
    return {"ok": True, "raw": out[-800:]}


def maitian_run_metrics(cfg: dict, timeout: int = 600) -> dict:
    """调用麦田 `metrics` 做只读采数（只采集，不发布）。"""
    st = engine_map(cfg).get("maitian", {})
    node = node_bin(cfg)
    if not st.get("ready") or not node:
        return {"ok": False, "error": "麦田未就绪：缺少 engine/maitian 或 Node 运行时"}
    rc, out = run([node, "src/hub.mjs", "metrics"], timeout=timeout, cwd=st["path"])
    return {"ok": rc == 0, "error": "" if rc == 0 else out[-600:], "raw": out[-1500:]}
