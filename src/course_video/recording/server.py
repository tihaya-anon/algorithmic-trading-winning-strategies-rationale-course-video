from __future__ import annotations

import json
import os
import socketserver
import threading
from contextlib import AbstractContextManager
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote


class RootedHTTPRequestHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, directory: str, **kwargs):
        super().__init__(*args, directory=directory, **kwargs)


class PresentationServer(AbstractContextManager["PresentationServer"]):
    def __init__(self, *, root_dir: Path, host: str = "127.0.0.1", port: int = 8000):
        self.root_dir = root_dir
        self.host = host
        self.port = port
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def __enter__(self) -> "PresentationServer":
        handler = self._build_handler(self.root_dir)
        socketserver.TCPServer.allow_reuse_address = True
        self._httpd = ThreadingHTTPServer((self.host, self.port), handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2)

    def _build_handler(self, root_dir: Path):
        directory = os.fspath(root_dir)

        class Handler(RootedHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, directory=directory, **kwargs)

        return Handler


def build_presentation_url(*, root_dir: Path, html_path: Path, host: str, port: int) -> str:
    rel_path = html_path.relative_to(root_dir).as_posix()
    return f"http://{host}:{port}/{quote(rel_path)}"


def load_manifest_total_duration_ms(manifest_path: Path) -> int:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    slides = manifest.get("slides", [])
    return sum(int(slide.get("autoslide_ms", 0)) for slide in slides)
