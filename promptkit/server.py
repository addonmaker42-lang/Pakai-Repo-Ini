"""Server web lokal ringan (stdlib http.server) untuk PromptKit Workbench."""

from __future__ import annotations

import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict
from urllib.parse import urlparse

from .diff import diff_prompts
from .linter import lint_prompt
from .models import MODEL_CATALOG, estimate_all_models
from .optimizer import optimize_prompt
from .packer import pack_directory
from .templates import list_templates
from .tokenizer import analyze_text_stats

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def _make_handler(default_repo_dir: Path):
    class PromptKitHandler(BaseHTTPRequestHandler):
        server_version = "PromptKit/1.0"

        def _send_json(self, payload: Dict[str, Any], status: int = 200) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length > 2_000_000:
                raise ValueError("Payload terlalu besar (maksimal 2 MB).")
            raw = self.rfile.read(length) if length > 0 else b"{}"
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("JSON harus berupa object.")
            return data

        def _serve_static(self, req_path: str) -> None:
            target_name = "index.html" if req_path in ("/", "") else req_path.lstrip("/")
            candidate = (WEB_DIR / target_name).resolve()
            if WEB_DIR.resolve() not in candidate.parents and candidate != WEB_DIR.resolve():
                self._send_json({"error": "Akses ditolak."}, status=403)
                return
            if not candidate.exists() or not candidate.is_file():
                self._send_json({"error": "File tidak ditemukan."}, status=404)
                return
            mime, _ = mimetypes.guess_type(str(candidate))
            content = candidate.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path

            if path == "/api/health":
                self._send_json({"ok": True, "repo_root": str(default_repo_dir)})
                return
            if path == "/api/models":
                self._send_json({"models": [m.to_dict() for m in MODEL_CATALOG]})
                return
            if path == "/api/templates":
                self._send_json({"templates": list_templates()})
                return

            self._serve_static(path)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path

            try:
                body = self._read_json()
            except Exception as exc:
                self._send_json({"error": f"Request tidak valid: {exc}"}, status=400)
                return

            if path == "/api/analyze":
                text = str(body.get("text", ""))
                output_tokens = max(0, int(body.get("output_tokens", 500) or 0))
                stats = analyze_text_stats(text)
                lint = lint_prompt(text)
                models = estimate_all_models(int(stats["tokens"]), output_tokens)
                self._send_json({"stats": stats, "lint": lint, "models": models})
                return

            if path == "/api/diff":
                before = str(body.get("before", ""))
                after = str(body.get("after", ""))
                model_id = str(body.get("model", "gpt-4o"))
                output_tokens = max(0, int(body.get("output_tokens", 500) or 0))
                result = diff_prompts(before, after, model_id=model_id, output_tokens=output_tokens)
                self._send_json(result)
                return

            if path == "/api/optimize":
                text = str(body.get("text", ""))
                output_tokens = max(0, int(body.get("output_tokens", 500) or 0))
                result = optimize_prompt(text, output_tokens=output_tokens)
                self._send_json(result)
                return

            if path == "/api/pack":
                raw_dir = str(body.get("directory") or "").strip()
                target_dir = Path(raw_dir) if raw_dir else default_repo_dir
                fmt = "markdown" if body.get("format") == "markdown" else "xml"
                max_tokens = max(500, min(500_000, int(body.get("max_tokens", 32_000) or 32_000)))
                exts_raw = str(body.get("include_exts") or "").strip()
                include_exts = [e.strip() for e in exts_raw.split(",") if e.strip()] if exts_raw else None
                try:
                    result = pack_directory(
                        target_dir,
                        fmt=fmt,
                        max_tokens=max_tokens,
                        include_exts=include_exts,
                    )
                    self._send_json(result)
                except FileNotFoundError as exc:
                    self._send_json({"error": str(exc)}, status=404)
                except Exception as exc:
                    self._send_json({"error": f"Gagal mengemas direktori: {exc}"}, status=500)
                return

            self._send_json({"error": "Endpoint tidak ditemukan."}, status=404)

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

    return PromptKitHandler


def serve_workbench(host: str = "127.0.0.1", port: int = 8765, repo_dir: str | Path = ".") -> None:
    root = Path(repo_dir).resolve()
    handler = _make_handler(root)
    server = ThreadingHTTPServer((host, port), handler)
    print(f"PromptKit Workbench berjalan di http://{host}:{port}")
    print(f"Direktori repo default untuk Context Packer: {root}")
    print("Tekan Ctrl+C untuk berhenti.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer dihentikan.")
    finally:
        server.server_close()
