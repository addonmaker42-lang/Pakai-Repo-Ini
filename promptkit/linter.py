"""Linter kualitas & keamanan prompt AI (analisis statis lokal)."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Dict, List

from .tokenizer import estimate_tokens


@dataclass(frozen=True)
class LintIssue:
    code: str
    severity: str  # "error" | "warning" | "info"
    title: str
    message: str
    suggestion: str

    def to_dict(self) -> Dict[str, str]:
        return asdict(self)


_ROLE_RE = re.compile(
    r"\b(you are|act as|berperan sebagai|kamu adalah|anda adalah|role\s*:|peran\s*:)\b",
    re.IGNORECASE,
)
_FORMAT_RE = re.compile(
    r"\b(json|yaml|markdown|tabel|table|bullet|poin|list|daftar|schema|format\s+output|output\s+format|"
    r"format\s+jawaban|jawab\s+dalam\s+bentuk|xml|csv|sql|python|typescript)\b",
    re.IGNORECASE,
)
_CONSTRAINT_RE = re.compile(
    r"\b(jangan|do not|don't|avoid|hindari|must|harus|hanya|only|strictly|maksimal|max|minimum|"
    r"at most|tidak boleh|constraint|batasan|aturan|rules|wajib)\b",
    re.IGNORECASE,
)
_EXAMPLE_RE = re.compile(
    r"\b(contoh|example|misalnya|for instance|input\s*:|output\s*:|few-shot)\b",
    re.IGNORECASE,
)
_DELIMITER_RE = re.compile(r"(```|\"\"\"|---|<[\w-]+>.*?</[\w-]+>|###\s+\w+)", re.DOTALL)
_VAGUE_RE = re.compile(
    r"\b(bagus|keren|menarik|yang baik|as good as possible|better|improve it|something like|"
    r"etc\.?|dll\.?|dan lain-lain|sebagainya)\b",
    re.IGNORECASE,
)
_INJECTION_PATTERNS = [
    (
        "INJ001",
        re.compile(r"ignore (all )?(previous|above|prior) instructions", re.IGNORECASE),
        "Pola prompt injection klasik terdeteksi ('ignore previous instructions').",
    ),
    (
        "INJ002",
        re.compile(r"(abaikan|lupakan)\s+(semua\s+)?instruksi\s+(sebelumnya|di atas)", re.IGNORECASE),
        "Pola prompt injection berbahasa Indonesia terdeteksi ('abaikan instruksi sebelumnya').",
    ),
    (
        "INJ003",
        re.compile(r"\b(reveal|show|print|bocorkan|tampilkan)\s+(your\s+)?(system prompt|hidden instructions|api[_\s]?key)\b", re.IGNORECASE),
        "Potensi upaya ekstraksi system prompt atau kredensial.",
    ),
    (
        "INJ004",
        re.compile(r"\b(DAN mode|jailbreak|bypass (safety|filter|rules))\b", re.IGNORECASE),
        "Pola upaya melewati batasan keamanan model (jailbreak).",
    ),
]
_SECRET_RE = re.compile(
    r"(sk-[A-Za-z0-9]{16,}|AIza[0-9A-Za-z\-_]{20,}|ghp_[A-Za-z0-9]{20,}|"
    r"(?:api[_-]?key|password|secret|token)\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{12,}['\"]?)",
    re.IGNORECASE,
)
_CONFLICT_PAIRS = [
    (
        re.compile(r"\b(singkat|concise|brief|short)\b", re.IGNORECASE),
        re.compile(r"\b(sangat detail|exhaustive|comprehensive|mendalam dan panjang|as detailed as possible)\b", re.IGNORECASE),
        "Instruksi panjang mungkin bertentangan: meminta jawaban singkat sekaligus sangat detail.",
    ),
    (
        re.compile(r"\b(hanya json|json only|only return json)\b", re.IGNORECASE),
        re.compile(r"\b(jelaskan langkah|explain your reasoning|sertakan penjelasan)\b", re.IGNORECASE),
        "Konflik format: meminta output hanya JSON tetapi juga meminta penjelasan naratif.",
    ),
]


def _grade(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 75:
        return "B"
    if score >= 60:
        return "C"
    if score >= 40:
        return "D"
    return "F"


def lint_prompt(text: str) -> Dict[str, object]:
    """Analisis kualitas, struktur, dan keamanan sebuah prompt."""
    stripped = text.strip()
    issues: List[LintIssue] = []

    if not stripped:
        return {
            "score": 0,
            "grade": "F",
            "signals": {
                "has_role": False,
                "has_output_format": False,
                "has_constraints": False,
                "has_examples": False,
                "has_delimiters": False,
            },
            "issues": [
                LintIssue(
                    code="PRM000",
                    severity="error",
                    title="Prompt kosong",
                    message="Tidak ada teks prompt untuk dianalisis.",
                    suggestion="Tulis tujuan utama, konteks, batasan, dan format output yang diinginkan.",
                ).to_dict()
            ],
            "summary": {"errors": 1, "warnings": 0, "infos": 0},
        }

    tokens = estimate_tokens(stripped)
    has_role = bool(_ROLE_RE.search(stripped))
    has_format = bool(_FORMAT_RE.search(stripped))
    has_constraints = bool(_CONSTRAINT_RE.search(stripped))
    has_examples = bool(_EXAMPLE_RE.search(stripped))
    has_delimiters = bool(_DELIMITER_RE.search(stripped))

    # Mulai dari 100 lalu kurangi berdasarkan kekurangan/risiko nyata.
    score = 100

    # 1. Panjang prompt
    if tokens < 12:
        score -= 22
        issues.append(
            LintIssue(
                code="LEN001",
                severity="warning",
                title="Prompt terlalu singkat",
                message=f"Estimasi hanya {tokens} token; model mungkin menebak konteks terlalu banyak.",
                suggestion="Tambahkan konteks tugas, target audiens, atau kriteria hasil yang jelas.",
            )
        )
    elif tokens > 8000:
        score -= 8
        issues.append(
            LintIssue(
                code="LEN002",
                severity="info",
                title="Prompt sangat panjang",
                message=f"Estimasi {tokens} token; biaya input dan latensi bisa meningkat signifikan.",
                suggestion="Pisahkan dokumen referensi ke retrieval/context packing dan rapikan instruksi berulang.",
            )
        )

    # 2. Elemen struktur prompt engineering
    if not has_role:
        score -= 10
        issues.append(
            LintIssue(
                code="STR001",
                severity="info",
                title="Peran / perspektif belum disebutkan",
                message="Tidak ditemukan penetapan peran seperti 'Kamu adalah ...' atau 'Act as ...'.",
                suggestion="Tambahkan peran spesifik bila tugas butuh sudut pandang atau keahlian tertentu.",
            )
        )
    if not has_format:
        score -= 15
        issues.append(
            LintIssue(
                code="STR002",
                severity="warning",
                title="Format output belum eksplisit",
                message="Prompt belum menentukan bentuk keluaran (Markdown, JSON, tabel, daftar poin, dll.).",
                suggestion="Tentukan format output secara tegas agar hasil lebih konsisten dan mudah dipakai ulang.",
            )
        )
    if not has_constraints:
        score -= 12
        issues.append(
            LintIssue(
                code="STR003",
                severity="info",
                title="Batasan / kriteria negatif belum ada",
                message="Belum ada aturan tentang apa yang harus dihindari atau batas panjang/gaya.",
                suggestion="Tambahkan batasan seperti 'maksimal 5 poin', 'tanpa jargon', atau 'jika tidak tahu, katakan tidak tahu'.",
            )
        )
    if not has_examples and tokens >= 35:
        score -= 6
        issues.append(
            LintIssue(
                code="STR004",
                severity="info",
                title="Belum ada contoh (few-shot)",
                message="Untuk tugas ekstraksi, klasifikasi, atau gaya tulis tertentu, 1–2 contoh sangat membantu.",
                suggestion="Sertakan minimal satu contoh Input -> Output bila membutuhkan konsistensi tinggi.",
            )
        )
    if not has_delimiters and len(stripped.splitlines()) >= 6:
        score -= 6
        issues.append(
            LintIssue(
                code="STR005",
                severity="info",
                title="Pemisah bagian belum dipakai",
                message="Prompt multi-baris belum memakai delimiter seperti ###, ```, atau tag <context>.",
                suggestion="Gunakan pemisah visual agar instruksi tidak tercampur dengan data input.",
            )
        )

    # 3. Frasa kabur / ambigu
    vague_matches = sorted({m.group(0).lower() for m in _VAGUE_RE.finditer(stripped)})
    if vague_matches:
        score -= min(12, 4 * len(vague_matches))
        issues.append(
            LintIssue(
                code="QLT001",
                severity="warning",
                title="Mengandung frasa yang kurang spesifik",
                message=f"Ditemukan kata/frasa ambigu: {', '.join(vague_matches[:5])}.",
                suggestion="Ganti dengan kriteria yang bisa diukur (misalnya jumlah kata, nada bahasa, atau struktur).",
            )
        )

    # 4. Instruksi yang saling bertentangan
    for pat_a, pat_b, msg in _CONFLICT_PAIRS:
        if pat_a.search(stripped) and pat_b.search(stripped):
            score -= 12
            issues.append(
                LintIssue(
                    code="QLT002",
                    severity="warning",
                    title="Potensi instruksi bertentangan",
                    message=msg,
                    suggestion="Pilih salah satu prioritas atau jelaskan kapan masing-masing aturan berlaku.",
                )
            )

    # 5. Pemeriksaan keamanan: prompt injection & kebocoran secret
    for code, pattern, msg in _INJECTION_PATTERNS:
        if pattern.search(stripped):
            score -= 22
            issues.append(
                LintIssue(
                    code=code,
                    severity="error",
                    title="Risiko prompt injection terdeteksi",
                    message=msg,
                    suggestion="Hapus instruksi berisiko atau isolasi teks eksternal di dalam delimiter data tidak tepercaya.",
                )
            )

    if _SECRET_RE.search(stripped):
        score -= 25
        issues.append(
            LintIssue(
                code="SEC001",
                severity="error",
                title="Potensi kredensial / API key di dalam prompt",
                message="Teks tampak mengandung pola token, password, atau API key.",
                suggestion="Jangan kirim rahasia ke model AI. Ganti dengan placeholder seperti <API_KEY>.",
            )
        )

    score = max(0, min(100, score))

    # Urutkan error -> warning -> info
    order = {"error": 0, "warning": 1, "info": 2}
    issues.sort(key=lambda i: (order.get(i.severity, 9), i.code))

    summary = {
        "errors": sum(1 for i in issues if i.severity == "error"),
        "warnings": sum(1 for i in issues if i.severity == "warning"),
        "infos": sum(1 for i in issues if i.severity == "info"),
    }

    return {
        "score": score,
        "grade": _grade(score),
        "signals": {
            "has_role": has_role,
            "has_output_format": has_format,
            "has_constraints": has_constraints,
            "has_examples": has_examples,
            "has_delimiters": has_delimiters,
        },
        "issues": [i.to_dict() for i in issues],
        "summary": summary,
    }
