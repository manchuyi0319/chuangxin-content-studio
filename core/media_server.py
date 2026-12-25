"""本机媒体服务：仅 127.0.0.1 随机端口，提供 workspace 内文件（支持 Range，供视频预览/下载）。"""
from __future__ import annotations

import mimetypes
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from . import paths

mimetypes.add_type("video/mp4", ".mp4")
mimetypes.add_type("image/jpeg", ".jpg")
mimetypes.add_type("image/png", ".png")
mimetypes.add_type("text/markdown", ".md")


class MediaHandler(BaseHTTPRequestHandler):
    server_version = "ChuangxinMedia/1.0"

    def log_message(self, fmt, *args):  # noqa: A002
        return

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Range, Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS")

    def do_OPTIONS(self):  # noqa: N802
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_HEAD(self):  # noqa: N802
        self._serve(head_only=True)

    def do_GET(self):  # noqa: N802
        self._serve(head_only=False)

    def _serve(self, head_only: bool):
        raw = self.path.split("?", 1)[0]
        if not raw.startswith("/media/"):
            self.send_error(404)
            return
        rel = unquote(raw[len("/media/") :])
        root = Path(self.server.root_dir).resolve()  # type: ignore[attr-defined]
        try:
            fp = (root / rel).resolve()
            if not str(fp).lower().startswith(str(root).lower()) or not fp.is_file():
                self.send_error(404)
                return
        except Exception:
            self.send_error(404)
            return
        size = fp.stat().st_size
        ctype = mimetypes.guess_type(str(fp))[0] or "application/octet-stream"
        start, end = 0, size - 1
        status = 200
        rng = self.headers.get("Range")
        if rng:
            m = re.match(r"bytes=(\d*)-(\d*)", rng.strip())
            if m:
                if m.group(1):
                    start = int(m.group(1))
                if m.group(2):
                    end = min(int(m.group(2)), size - 1)
                elif not m.group(1):
                    start = max(0, size - 1024 * 1024)
                if start > end or start >= size:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self._cors()
                    self.end_headers()
                    return
                status = 206
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-store")
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self._cors()
        self.end_headers()
        if head_only:
            return
        try:
            with fp.open("rb") as f:
                f.seek(start)
                remain = length
                while remain > 0:
                    chunk = f.read(min(256 * 1024, remain))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remain -= len(chunk)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            return


class MediaServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, root_dir: str, port: int = 0):
        self.root_dir = root_dir
        super().__init__(("127.0.0.1", port), MediaHandler)


_STARTED = {"port": 0}


def start_media_server() -> str:
    """启动媒体服务并返回 media_base（如 http://127.0.0.1:53211/media/）。幂等：多次调用复用首次结果。"""
    if _STARTED["port"]:
        return f"http://127.0.0.1:{_STARTED['port']}/media/"
    srv = MediaServer(str(paths.workspace()), 0)
    port = srv.server_address[1]
    _STARTED["port"] = port
    t = threading.Thread(target=srv.serve_forever, name="cx-media", daemon=True)
    t.start()
    return f"http://127.0.0.1:{port}/media/"


def media_base() -> str:
    if not _STARTED["port"]:
        return start_media_server()
    return f"http://127.0.0.1:{_STARTED['port']}/media/"


def media_url(rel_path: str) -> str:
    """把 workspace 相对路径转成可访问 URL。"""
    if not rel_path:
        return ""
    from urllib.parse import quote

    return media_base() + quote(rel_path.replace("\\", "/"), safe="/")
