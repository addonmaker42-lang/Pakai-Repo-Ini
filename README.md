# PromptKit

Toolkit lokal ringan (tanpa API key & tanpa dependensi eksternal) untuk **menganalisis, mengoptimalkan, membandingkan, dan mengemas konteks prompt AI**.

Cocok dipakai oleh developer, peneliti, pelajar, maupun tim produk yang sehari-hari bekerja dengan ChatGPT, Claude, Gemini, DeepSeek, atau model open-weights.

## Fitur Utama

1. **Estimasi Token & Statistik Prompt**
   - Menghitung perkiraan token untuk teks bahasa Indonesia/Inggris, kode, JSON, maupun karakter CJK.
   - Menampilkan rentang estimasi (±12%) serta komposisi kata, baris, karakter, dan blok kode.
2. **Linter Kualitas & Keamanan Prompt**
   - Memberikan skor `0–100` (grade `A–F`).
   - Memeriksa elemen penting: peran (*role*), format output, batasan (*constraints*), contoh (*few-shot*), dan delimiter.
   - Mendeteksi frasa ambigu, instruksi yang saling bertentangan, pola *prompt injection*, serta potensi kebocoran API key/secret.
3. **Perbandingan Biaya & Context Window**
   - Membandingkan estimasi biaya input + output (per 1 request, 1.000 request, dan 100.000 request) di berbagai model AI populer (GPT-4o, GPT-4o mini, Claude Sonnet 4, Claude 3.5 Haiku, Gemini 2.5 Flash/Pro, DeepSeek V3, Llama 3.3 70B).
   - Tarif bersifat indikatif USD per 1M token.
4. **Prompt Diff (v1 vs v2)**
   - Membandingkan dua versi prompt untuk melihat selisih token, biaya, skor kualitas, serta *unified diff* per baris.
5. **Repo-to-Context Packer**
   - Mengemas isi direktori/repository menjadi satu blok **XML** atau **Markdown** siap tempel ke LLM dengan batas anggaran token (*token budget*) dan filter ekstensi.
   - Secara otomatis melewati file biner, `.env`, `.git`, `node_modules`, `__pycache__`, dan lockfile.
6. **Pustaka Template Prompt**
   - Kumpulan template terstruktur siap pakai (code review, debugging, ekstraksi JSON, ringkasan dokumen, dan perancangan spesifikasi fitur).
7. **Workbench Web UI Lokal**
   - Antarmuka web bersih & responsif yang dijalankan langsung dengan `http.server` bawaan Python.

## Persyaratan

- Python **3.10+** (tanpa `pip install` apa pun — 100% Python standard library).

## Cara Pakai (CLI)

```bash
# 1. Analisis lengkap (token, skor kualitas, saran, dan biaya model)
python3 -m promptkit analyze examples/prompt_v2.txt

# 2. Linting ketat untuk CI/script (exit code 1 bila skor < 75 atau ada error)
python3 -m promptkit lint examples/prompt_v1.txt --min-score 75

# 3. Bandingkan biaya antar model AI
python3 -m promptkit cost examples/prompt_v2.txt --output-tokens 800

# 4. Bandingkan prompt versi lama vs baru
python3 -m promptkit diff examples/prompt_v1.txt examples/prompt_v2.txt

# 5. Kemas isi repository menjadi konteks prompt XML / Markdown
python3 -m promptkit pack . --format markdown --max-tokens 16000 --ext .py,.md -o context.md

# 6. Optimalkan prompt mentah secara lokal (termasuk redaksi secret & skor sebelum/sesudah)
python3 -m promptkit optimize examples/prompt_v1.txt

# 7. Jalankan suite evaluasi prompt (mode local / ollama / openai)
python3 -m promptkit eval examples/eval_suite.json --provider local
# python3 -m promptkit eval examples/eval_suite.json --provider ollama --model llama3.2
# OPENAI_API_KEY=... python3 -m promptkit eval examples/eval_suite.json --provider openai --model gpt-4o-mini

# 8. Lihat atau cetak template prompt siap pakai
python3 -m promptkit templates
python3 -m promptkit templates code-review

# 9. Jalankan Workbench Web UI lokal
python3 -m promptkit serve --port 8765
```

> Semua perintah analisis (`analyze`, `lint`, `cost`) juga menerima input lewat `stdin` (mis. `cat prompt.txt | python3 -m promptkit analyze`) dan mendukung flag `--json`.

## Struktur Proyek

```text
Pakai-Repo-Ini/
├── promptkit/
│   ├── models.py       # Katalog model AI, context window, & kalkulator biaya
│   ├── tokenizer.py    # Estimasi token heuristik & statistik teks
│   ├── linter.py       # Analisis kualitas, konflik instruksi, injection & secret check
│   ├── diff.py         # Perbandingan prompt v1 vs v2
│   ├── packer.py       # Repo-to-Context Packer (XML/Markdown + token budget)
│   ├── templates.py    # Pustaka template prompt AI
│   ├── server.py       # Server web lokal & REST API JSON
│   └── cli.py          # Antarmuka CLI
├── web/
│   ├── index.html      # PromptKit Workbench UI
│   ├── styles.css      # Desain antarmuka (Vanilla CSS)
│   └── app.js          # Logika interaktif
├── examples/
│   ├── prompt_v1.txt   # Contoh prompt sebelum optimasi
│   └── prompt_v2.txt   # Contoh prompt sesudah optimasi
└── tests/
    └── test_promptkit.py
```

## Menjalankan Pengujian

```bash
python3 -m unittest discover -s tests -v
```
