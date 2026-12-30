"""Repo-to-Context Packer: mengemas file proyek menjadi konteks prompt AI yang rapi."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set
from xml.sax.saxutils import escape

from .tokenizer import estimate_tokens

DEFAULT_IGNORE_DIRS: Set[str] = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    "dist",
    "build",
    ".next",
    ".pytest_cache",
    ".mypy_cache",
    ".idea",
    ".vscode",
    "coverage",
    "target",
}

DEFAULT_IGNORE_EXTS: Set[str] = {
    ".pyc",
    ".pyo",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".pdf",
    ".zip",
    ".tar",
    ".gz",
    ".woff",
    ".woff2",
    ".ttf",
    ".eot",
    ".mp3",
    ".mp4",
    ".mov",
    ".sqlite",
    ".db",
    ".lock",
    ".bin",
    ".exe",
    ".so",
    ".dylib",
}

DEFAULT_IGNORE_FILES: Set[str] = {
    ".env",
    ".env.local",
    ".DS_Store",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
}


def _is_binary_bytes(sample: bytes) -> bool:
    return b"\x00" in sample


def _read_text_file(path: Path, max_bytes: int) -> Optional[str]:
    try:
        if path.stat().st_size > max_bytes:
            return None
        raw = path.read_bytes()
    except OSError:
        return None
    if _is_binary_bytes(raw[:2048]):
        return None
    return raw.decode("utf-8", errors="replace")


def pack_directory(
    root_dir: str | Path,
    *,
    fmt: str = "xml",
    max_tokens: int = 32_000,
    max_file_bytes: int = 120_000,
    include_exts: Optional[Sequence[str]] = None,
) -> Dict[str, object]:
    """Scan direktori dan kemas file teks ke dalam format XML atau Markdown."""
    root = Path(root_dir).resolve()
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Direktori tidak ditemukan: {root}")

    allowed_exts = (
        {e.lower() if e.startswith(".") else f".{e.lower()}" for e in include_exts if e.strip()}
        if include_exts
        else None
    )

    included_files: List[Dict[str, object]] = []
    skipped_files: List[Dict[str, str]] = []
    chunks: List[str] = []
    total_tokens = 0

    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in DEFAULT_IGNORE_DIRS and not d.startswith(".git"))
        for name in sorted(files):
            if name in DEFAULT_IGNORE_FILES:
                skipped_files.append({"path": str(Path(current, name).relative_to(root)), "reason": "ignored-file"})
                continue

            file_path = Path(current, name)
            rel_path = file_path.relative_to(root).as_posix()
            ext = file_path.suffix.lower()

            if ext in DEFAULT_IGNORE_EXTS:
                skipped_files.append({"path": rel_path, "reason": "binary-or-asset"})
                continue

            if allowed_exts is not None and ext not in allowed_exts:
                skipped_files.append({"path": rel_path, "reason": "ext-filtered"})
                continue

            content = _read_text_file(file_path, max_file_bytes)
            if content is None:
                skipped_files.append({"path": rel_path, "reason": "too-large-or-binary"})
                continue

            file_tokens = estimate_tokens(content) + 12
            if total_tokens + file_tokens > max_tokens:
                skipped_files.append({"path": rel_path, "reason": "token-budget"})
                continue

            total_tokens += file_tokens
            included_files.append(
                {
                    "path": rel_path,
                    "bytes": len(content.encode("utf-8")),
                    "lines": len(content.splitlines()),
                    "tokens": file_tokens,
                }
            )

            if fmt == "markdown":
                lang = ext.lstrip(".") or "text"
                chunks.append(f"### `{rel_path}`\n```{lang}\n{content.rstrip()}\n```")
            else:
                chunks.append(f'  <file path="{escape(rel_path)}">\n{escape(content.rstrip())}\n  </file>')

    tree_list = "\n".join(f"- {item['path']}" for item in included_files)
    if fmt == "markdown":
        packed = (
            f"# Context Repository: {root.name}\n\n"
            f"## File yang disertakan ({len(included_files)})\n{tree_list}\n\n"
            f"## Isi File\n\n" + "\n\n".join(chunks)
        )
    else:
        packed = (
            f'<repository name="{escape(root.name)}" files="{len(included_files)}" '
            f'estimated_tokens="{total_tokens}">\n'
            + "\n".join(chunks)
            + "\n</repository>"
        )

    return {
        "root": str(root),
        "format": fmt,
        "max_tokens": max_tokens,
        "estimated_tokens": estimate_tokens(packed),
        "included_count": len(included_files),
        "skipped_count": len(skipped_files),
        "included_files": included_files,
        "skipped_files": skipped_files[:50],
        "content": packed,
    }
