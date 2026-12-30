"""Pustaka template prompt AI siap pakai untuk tugas engineering & produktivitas."""

from __future__ import annotations

from typing import Dict, List

TEMPLATES: List[Dict[str, str]] = [
    {
        "id": "code-review",
        "title": "Code Review Senior Engineer",
        "category": "Engineering",
        "description": "Review kode secara tajam: bug, edge case, performa, dan keamanan.",
        "prompt": (
            "Kamu adalah seorang Senior Software Engineer yang teliti.\n\n"
            "Tugas:\n"
            "Review potongan kode di dalam tag <code> di bawah ini.\n\n"
            "Aturan:\n"
            "- Fokus pada bug nyata, celah keamanan, edge case, dan masalah keterbacaan.\n"
            "- Jangan memberikan komentar gaya kosmetik yang tidak berdampak.\n"
            "- Jika tidak ada masalah kritis, nyatakan secara eksplisit.\n\n"
            "Format output:\n"
            "Gunakan Markdown dengan bagian:\n"
            "1. **Ringkasan** (maksimal 2 kalimat)\n"
            "2. **Temuan** (tabel: Prioritas | Lokasi | Masalah | Rekomendasi)\n"
            "3. **Contoh Perbaikan** (hanya untuk temuan prioritas tinggi)\n\n"
            "<code>\n{{TEMPEL_KODE_DI_SINI}}\n</code>"
        ),
    },
    {
        "id": "bug-debugger",
        "title": "Debugger Akar Masalah",
        "category": "Engineering",
        "description": "Mendiagnosis error tanpa menebak-nebak dan memberikan langkah verifikasi.",
        "prompt": (
            "Berperan sebagai engineer spesialis debugging sistem produksi.\n\n"
            "Konteks masalah:\n"
            "### Gejala & Error Log\n"
            "```\n{{TEMPEL_ERROR_DI_SINI}}\n```\n\n"
            "### Potongan Kode Terkait\n"
            "```\n{{TEMPEL_KODE_DI_SINI}}\n```\n\n"
            "Batasan:\n"
            "- Jangan berasumsi tanpa menyebutkannya secara eksplisit.\n"
            "- Urutkan hipotesis dari kemungkinan tertinggi ke terendah.\n\n"
            "Format jawaban:\n"
            "- **Hipotesis Akar Masalah** (maksimal 3 poin)\n"
            "- **Langkah Reproduksi / Verifikasi**\n"
            "- **Perbaikan Minimal** yang paling aman"
        ),
    },
    {
        "id": "json-extractor",
        "title": "Ekstraktor Data ke JSON",
        "category": "Data & Otomasi",
        "description": "Mengubah teks bebas menjadi JSON terstruktur yang konsisten.",
        "prompt": (
            "Kamu adalah sistem ekstraksi informasi yang presisi.\n\n"
            "Tugas:\n"
            "Ekstrak informasi dari teks di dalam <source_text> menjadi JSON valid sesuai skema berikut:\n"
            "{\n"
            '  "judul": string | null,\n'
            '  "ringkasan": string,\n'
            '  "entitas": string[],\n'
            '  "tindakan_selanjutnya": string[]\n'
            "}\n\n"
            "Aturan:\n"
            "- Kembalikan hanya JSON valid tanpa teks tambahan di luar blok JSON.\n"
            "- Jika suatu informasi tidak tersedia di teks, isi dengan null atau array kosong.\n"
            "- Jangan mengarang fakta baru.\n\n"
            "Contoh:\n"
            "Input: \"Rapat produk besok membahas rilis v2. Tim QA diminta cek halaman login.\"\n"
            "Output: {\"judul\":\"Rapat produk\",\"ringkasan\":\"Pembahasan rilis v2.\",\"entitas\":[\"Tim QA\"],\"tindakan_selanjutnya\":[\"Cek halaman login\"]}\n\n"
            "<source_text>\n{{TEMPEL_TEKS_DI_SINI}}\n</source_text>"
        ),
    },
    {
        "id": "doc-summarizer",
        "title": "Ringkasan Dokumen Eksekutif",
        "category": "Produktivitas",
        "description": "Meringkas artikel panjang atau notulen rapat menjadi poin aksi.",
        "prompt": (
            "Kamu adalah asisten riset yang mampu menyaring inti dokumen secara padat.\n\n"
            "Tugas:\n"
            "Ringkas dokumen di dalam <document> untuk pembaca yang hanya punya waktu 1 menit.\n\n"
            "Batasan:\n"
            "- Gunakan Bahasa Indonesia yang jelas dan langsung ke inti.\n"
            "- Jangan menambahkan opini di luar isi dokumen.\n"
            "- Jika ada angka atau tenggat waktu, wajib pertahankan secara akurat.\n\n"
            "Format output (Markdown):\n"
            "1. **Inti Utama** (1 kalimat)\n"
            "2. **Poin Penting** (maksimal 5 bullet)\n"
            "3. **Keputusan & Tindak Lanjut** (jika ada)\n\n"
            "<document>\n{{TEMPEL_DOKUMEN_DI_SINI}}\n</document>"
        ),
    },
    {
        "id": "spec-architect",
        "title": "Perancang Spesifikasi Fitur",
        "category": "Produk & Desain",
        "description": "Mengubah ide kasar menjadi PRD teknis singkat yang siap dieksekusi.",
        "prompt": (
            "Berperan sebagai Technical Product Manager.\n\n"
            "Ide fitur:\n"
            "\"\"\"\n{{JELASKAN_IDE_FITUR}}\n\"\"\"\n\n"
            "Batasan:\n"
            "- Fokus pada versi MVP yang realistis.\n"
            "- Cantumkan risiko teknis dan asumsi yang perlu divalidasi.\n"
            "- Maksimal 400 kata agar mudah ditinjau tim.\n\n"
            "Format output Markdown:\n"
            "- **Masalah yang Diselesaikan**\n"
            "- **Cakupan MVP** (daftar checklist)\n"
            "- **Di Luar Cakupan (Non-goals)**\n"
            "- **Risiko & Pertanyaan Terbuka**\n"
            "- **Kriteria Selesai (Acceptance Criteria)**"
        ),
    },
]


def list_templates() -> List[Dict[str, str]]:
    return TEMPLATES


def get_template(template_id: str) -> Dict[str, str] | None:
    for tpl in TEMPLATES:
        if tpl["id"] == template_id:
            return tpl
    return None
