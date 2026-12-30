"""Optimizer prompt lokal deterministik (tanpa API key).

Mengubah prompt yang masih mentah menjadi versi yang lebih terstruktur dengan
penambahan peran, batasan, delimiter, dan format output eksplisit.
"""

from __future__ import annotations

import re
from typing import Dict, List

from .diff import diff_prompts
from .linter import lint_prompt

_SECRET_SUB_RE = re.compile(
    r"(sk-[A-Za-z0-9]{16,}|AIza[0-9A-Za-z\-_]{20,}|ghp_[A-Za-z0-9]{20,})",
)
_VAGUE_CLEAN_RE = re.compile(
    r"\b(dan lain-lain|dll\.?|etc\.?|sebagainya)\b",
    re.IGNORECASE,
)


def optimize_prompt(
    text: str,
    *,
    role: str = "asisten AI profesional yang teliti dan objektif",
    output_format: str = "Markdown terstruktur dengan ringkasan singkat dan poin-poin jelas",
    model_id: str = "gpt-4o",
    output_tokens: int = 500,
) -> Dict[str, object]:
    """Hasilkan versi prompt yang dioptimalkan beserta daftar perubahan dan perbandingan skor."""
    original = text.strip()
    if not original:
        return {
            "original": text,
            "optimized": "",
            "changes": [],
            "comparison": diff_prompts(text, "", model_id=model_id, output_tokens=output_tokens),
        }

    lint_before = lint_prompt(original)
    signals = lint_before["signals"]
    changes: List[str] = []

    cleaned = original
    if _SECRET_SUB_RE.search(cleaned):
        cleaned = _SECRET_SUB_RE.sub("<SECRET_REDACTED>", cleaned)
        changes.append("Menyamarkan pola API key/token menjadi placeholder <SECRET_REDACTED>.")

    if _VAGUE_CLEAN_RE.search(cleaned):
        cleaned = _VAGUE_CLEAN_RE.sub("", cleaned)
        cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
        cleaned = re.sub(r"[ \t]+([.,;:])", r"\1", cleaned)
        changes.append("Menghapus kata penutup ambigu (seperti 'dll.' / 'etc.').")

    sections: List[str] = []

    if not signals["has_role"]:
        sections.append(f"Kamu adalah {role}.")
        changes.append("Menambahkan definisi peran agar jawaban lebih fokus.")

    if signals["has_delimiters"]:
        sections.append(f"### Tugas Utama\n{cleaned}")
    else:
        sections.append(f"### Tugas Utama\n\"\"\"\n{cleaned}\n\"\"\"")
        changes.append("Membungkus instruksi/konteks dengan delimiter agar bagian tugas terpisah jelas.")

    constraints: List[str] = []
    if not signals["has_constraints"]:
        constraints.extend(
            [
                "- Jawab langsung ke inti tanpa pengantar bertele-tele.",
                "- Jangan mengarang fakta; jika informasi kurang, sebutkan asumsi atau keterbatasannya secara eksplisit.",
                "- Hindari frasa umum yang tidak dapat diukur.",
            ]
        )
        changes.append("Menambahkan batasan kualitas dan pencegahan halusinasi.")

    if any(issue["code"] == "QLT002" for issue in lint_before["issues"]):
        constraints.append("- Prioritaskan kejelasan dan konsistensi format dibanding panjang jawaban.")
        changes.append("Menambahkan aturan prioritas untuk meredam potensi instruksi bertentangan.")

    if constraints:
        sections.append("### Batasan\n" + "\n".join(constraints))

    if not signals["has_output_format"]:
        sections.append(f"### Format Output\nGunakan {output_format}.")
        changes.append("Menetapkan format output secara eksplisit.")

    if not signals["has_examples"]:
        sections.append(
            "### Contoh (opsional)\n"
            "Jika diperlukan, ikuti pola Input -> Output berikut agar hasil konsisten."
        )
        changes.append("Menyediakan slot contoh few-shot untuk menjaga konsistensi output.")

    optimized = "\n\n".join(sections).strip()
    comparison = diff_prompts(original, optimized, model_id=model_id, output_tokens=output_tokens)

    return {
        "original": original,
        "optimized": optimized,
        "changes": changes,
        "comparison": comparison,
    }
