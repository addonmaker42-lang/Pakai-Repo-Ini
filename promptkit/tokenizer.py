"""Estimator token heuristik lokal tanpa dependensi eksternal.

Memberikan estimasi praktis untuk teks bahasa Indonesia/Inggris, potongan kode,
JSON, dan karakter CJK sehingga aman dipakai offline sebelum memanggil API LLM.
"""

from __future__ import annotations

import math
import re
from typing import Dict

_CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]")
_WORD_RE = re.compile(r"[A-Za-z0-9_]+")
_PUNCT_RE = re.compile(r"[^\w\s]", re.UNICODE)
_CODE_HINT_RE = re.compile(
    r"(```|def\s+\w+\(|function\s+\w+\(|class\s+\w+|import\s+|const\s+\w+\s*=|=>|[{}\[\];]{2,})"
)


def estimate_tokens(text: str) -> int:
    """Estimasikan jumlah token LLM secara heuristik."""
    if not text:
        return 0

    cjk_chars = len(_CJK_RE.findall(text))
    non_cjk_text = _CJK_RE.sub(" ", text)

    words = _WORD_RE.findall(non_cjk_text)
    puncts = _PUNCT_RE.findall(non_cjk_text)
    newlines = text.count("\n")

    # Kata pendek biasanya 1 token; kata panjang/camelCase/identifier sering terpecah.
    word_tokens = 0.0
    for word in words:
        length = len(word)
        if length <= 4:
            word_tokens += 1.0
        elif length <= 8:
            word_tokens += 1.25
        else:
            word_tokens += max(1.5, length / 4.2)

    # Tanda baca rapat (seperti kode/JSON) cenderung menambah token.
    punct_tokens = len(puncts) * 0.55
    newline_tokens = newlines * 0.35

    # CJK biasanya ~1 token per karakter atau sedikit lebih padat.
    cjk_tokens = cjk_chars * 1.1

    raw = word_tokens + punct_tokens + newline_tokens + cjk_tokens

    # Penyesuaian kecil jika teks didominasi kode / markup terstruktur.
    if _CODE_HINT_RE.search(text):
        raw *= 1.05

    return max(1, int(math.ceil(raw)))


def analyze_text_stats(text: str) -> Dict[str, object]:
    """Ringkasan statistik teks dan komposisi prompt."""
    chars = len(text)
    chars_no_ws = len(re.sub(r"\s+", "", text))
    words = len(re.findall(r"\S+", text))
    lines = 0 if not text else len(text.splitlines())
    paragraphs = 0 if not text.strip() else len([p for p in re.split(r"\n\s*\n", text.strip()) if p.strip()])
    code_blocks = len(re.findall(r"```", text)) // 2
    tokens = estimate_tokens(text)
    chars_per_token = round(chars / tokens, 2) if tokens > 0 else 0.0

    # Rentang estimasi (±12%) agar pengguna sadar ini perkiraan lokal.
    low = max(0, int(math.floor(tokens * 0.88)))
    high = int(math.ceil(tokens * 1.12))

    return {
        "tokens": tokens,
        "token_range": {"low": low, "high": high},
        "characters": chars,
        "characters_no_whitespace": chars_no_ws,
        "words": words,
        "lines": lines,
        "paragraphs": paragraphs,
        "code_blocks": code_blocks,
        "chars_per_token": chars_per_token,
        "estimated_reading_sec": round((words / 220) * 60, 1) if words else 0.0,
    }
