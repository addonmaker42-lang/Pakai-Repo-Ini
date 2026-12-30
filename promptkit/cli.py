"""Antarmuka baris perintah (CLI) untuk PromptKit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence

from .diff import diff_prompts
from .evaluator import load_eval_suite, run_eval_suite
from .linter import lint_prompt
from .models import estimate_all_models
from .optimizer import optimize_prompt
from .packer import pack_directory
from .server import serve_workbench
from .templates import get_template, list_templates
from .tokenizer import analyze_text_stats


def _read_input(path_arg: Optional[str]) -> str:
    if path_arg and path_arg != "-":
        return Path(path_arg).read_text(encoding="utf-8")
    if not sys.stdin.isatty():
        return sys.stdin.read()
    raise SystemExit("Berikan path file atau kirim teks prompt melalui stdin.")


def _print_analyze(text: str, output_tokens: int, as_json: bool) -> int:
    stats = analyze_text_stats(text)
    lint = lint_prompt(text)
    models = estimate_all_models(int(stats["tokens"]), output_tokens)
    payload = {"stats": stats, "lint": lint, "models": models}

    if as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0 if lint["summary"]["errors"] == 0 else 1

    rng = stats["token_range"]
    print(f"Skor Kualitas : {lint['score']}/100 (Grade {lint['grade']})")
    print(f"Estimasi Token: {stats['tokens']:,} (rentang {rng['low']:,}–{rng['high']:,})")
    print(f"Komposisi     : {stats['words']:,} kata | {stats['lines']:,} baris | {stats['characters']:,} karakter")
    print()

    if lint["issues"]:
        print("Temuan Analisis:")
        for issue in lint["issues"]:
            badge = issue["severity"].upper()
            print(f"  [{badge}] {issue['code']} — {issue['title']}")
            print(f"          {issue['message']}")
            print(f"          Saran: {issue['suggestion']}")
    else:
        print("Tidak ada masalah ditemukan. Prompt sudah rapi dan terstruktur.")

    print()
    print(f"Estimasi Biaya (asumsi output {output_tokens:,} token):")
    for m in models[:5]:
        print(
            f"  - {m['name']:<18} ${m['total_cost_usd']:.6f}/req  "
            f"| ${m['per_1k_requests_usd']:.4f}/1K req  "
            f"| {m['context_usage_pct']:.2f}% context"
        )
    return 0 if lint["summary"]["errors"] == 0 else 1


def _print_diff(before: str, after: str, model_id: str, output_tokens: int, as_json: bool) -> int:
    result = diff_prompts(before, after, model_id=model_id, output_tokens=output_tokens)
    if as_json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0

    d = result["delta"]
    print(f"Perbandingan Prompt (Model referensi: {d['model_id']})")
    print(
        f"  Token : {result['before']['stats']['tokens']} -> {result['after']['stats']['tokens']} "
        f"({d['tokens']:+d}, {d['tokens_pct']:+.1f}%)"
    )
    print(
        f"  Skor  : {result['before']['lint']['score']} -> {result['after']['lint']['score']} "
        f"({d['score']:+d})"
    )
    print(f"  Biaya : {d['cost_usd']:+.6f} USD / request")
    print()
    if result["unified_diff"]:
        print(result["unified_diff"])
    else:
        print("Tidak ada perbedaan baris.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="promptkit",
        description="PromptKit — Toolkit lokal untuk analisis, optimasi, diff, dan context packing prompt AI.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_analyze = sub.add_parser("analyze", help="Analisis token, kualitas lint, dan estimasi biaya prompt.")
    p_analyze.add_argument("file", nargs="?", default="-", help="Path file prompt (atau '-' untuk stdin).")
    p_analyze.add_argument("--output-tokens", type=int, default=500, help="Asumsi jumlah token output.")
    p_analyze.add_argument("--json", action="store_true", help="Tampilkan hasil dalam format JSON.")

    p_lint = sub.add_parser("lint", help="Cek kualitas & keamanan prompt (exit code 1 bila ada error).")
    p_lint.add_argument("file", nargs="?", default="-", help="Path file prompt (atau '-' untuk stdin).")
    p_lint.add_argument("--min-score", type=int, default=0, help="Gagal jika skor di bawah batas ini.")
    p_lint.add_argument("--json", action="store_true", help="Tampilkan hasil dalam format JSON.")

    p_cost = sub.add_parser("cost", help="Bandingkan estimasi biaya API antar model AI.")
    p_cost.add_argument("file", nargs="?", default="-", help="Path file prompt (atau '-' untuk stdin).")
    p_cost.add_argument("--output-tokens", type=int, default=500, help="Asumsi jumlah token output.")
    p_cost.add_argument("--json", action="store_true", help="Tampilkan hasil dalam format JSON.")

    p_diff = sub.add_parser("diff", help="Bandingkan dua versi prompt (v1 vs v2).")
    p_diff.add_argument("before", help="File prompt v1 (sebelum).")
    p_diff.add_argument("after", help="File prompt v2 (sesudah).")
    p_diff.add_argument("--model", default="gpt-4o", help="ID model referensi untuk delta biaya.")
    p_diff.add_argument("--output-tokens", type=int, default=500, help="Asumsi token output.")
    p_diff.add_argument("--json", action="store_true", help="Tampilkan hasil dalam format JSON.")

    p_pack = sub.add_parser("pack", help="Kemas isi repository menjadi konteks prompt XML/Markdown.")
    p_pack.add_argument("directory", nargs="?", default=".", help="Folder proyek yang ingin dikemas.")
    p_pack.add_argument("--format", choices=["xml", "markdown"], default="xml", help="Format output.")
    p_pack.add_argument("--max-tokens", type=int, default=32_000, help="Batas anggaran token.")
    p_pack.add_argument("--ext", default="", help="Filter ekstensi dipisah koma, mis. .py,.js,.md")
    p_pack.add_argument("-o", "--output", help="Simpan hasil ke file (opsional).")

    p_tpl = sub.add_parser("templates", help="Daftar atau tampilkan template prompt siap pakai.")
    p_tpl.add_argument("id", nargs="?", help="ID template untuk mencetak isinya.")
    p_tpl.add_argument("--json", action="store_true", help="Tampilkan daftar dalam format JSON.")

    p_opt = sub.add_parser("optimize", help="Optimalkan prompt mentah secara lokal & lihat perbandingan skor.")
    p_opt.add_argument("file", nargs="?", default="-", help="Path file prompt (atau '-' untuk stdin).")
    p_opt.add_argument("--role", default="asisten AI profesional yang teliti dan objektif", help="Peran default.")
    p_opt.add_argument("--format", default="Markdown terstruktur dengan ringkasan singkat dan poin-poin jelas", help="Format output default.")
    p_opt.add_argument("--json", action="store_true", help="Tampilkan hasil dalam format JSON.")

    p_eval = sub.add_parser("eval", help="Jalankan suite evaluasi prompt dari file JSON.")
    p_eval.add_argument("suite", help="Path file JSON eval suite.")
    p_eval.add_argument("--provider", choices=["local", "ollama", "openai"], default="local", help="Mode runner.")
    p_eval.add_argument("--model", default="gpt-4o-mini", help="Nama model untuk provider ollama/openai.")
    p_eval.add_argument("--base-url", default=None, help="Base URL kustom (opsional).")
    p_eval.add_argument("--json", action="store_true", help="Tampilkan laporan dalam format JSON.")

    p_serve = sub.add_parser("serve", help="Jalankan PromptKit Workbench web UI secara lokal.")
    p_serve.add_argument("--host", default="127.0.0.1", help="Host binding (default: 127.0.0.1).")
    p_serve.add_argument("--port", type=int, default=8765, help="Port server (default: 8765).")
    p_serve.add_argument("--repo", default=".", help="Direktori default untuk Context Packer.")

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "analyze":
        return _print_analyze(_read_input(args.file), args.output_tokens, args.json)

    if args.command == "lint":
        text = _read_input(args.file)
        lint = lint_prompt(text)
        if args.json:
            print(json.dumps(lint, indent=2, ensure_ascii=False))
        else:
            print(f"Skor: {lint['score']}/100 (Grade {lint['grade']})")
            for issue in lint["issues"]:
                print(f"[{issue['severity'].upper()}] {issue['code']} {issue['title']}: {issue['message']}")
        failed = lint["summary"]["errors"] > 0 or lint["score"] < args.min_score
        return 1 if failed else 0

    if args.command == "cost":
        text = _read_input(args.file)
        stats = analyze_text_stats(text)
        models = estimate_all_models(int(stats["tokens"]), args.output_tokens)
        if args.json:
            print(json.dumps({"input_tokens": stats["tokens"], "output_tokens": args.output_tokens, "models": models}, indent=2))
            return 0
        print(f"Input: {stats['tokens']:,} token | Asumsi Output: {args.output_tokens:,} token\n")
        print(f"{'Model':<20} {'Per Req':>12} {'Per 1K Req':>12} {'Context %':>10}")
        print("-" * 58)
        for m in models:
            print(
                f"{m['name']:<20} ${m['total_cost_usd']:>11.6f} ${m['per_1k_requests_usd']:>11.4f} {m['context_usage_pct']:>9.2f}%"
            )
        return 0

    if args.command == "diff":
        before = Path(args.before).read_text(encoding="utf-8")
        after = Path(args.after).read_text(encoding="utf-8")
        return _print_diff(before, after, args.model, args.output_tokens, args.json)

    if args.command == "pack":
        exts = [e.strip() for e in args.ext.split(",") if e.strip()] if args.ext else None
        result = pack_directory(args.directory, fmt=args.format, max_tokens=args.max_tokens, include_exts=exts)
        if args.output:
            Path(args.output).write_text(str(result["content"]), encoding="utf-8")
            print(
                f"Tersimpan ke {args.output} ({result['included_count']} file, "
                f"~{result['estimated_tokens']:,} token, {result['skipped_count']} dilewati)."
            )
        else:
            print(result["content"])
        return 0

    if args.command == "templates":
        if args.id:
            tpl = get_template(args.id)
            if not tpl:
                raise SystemExit(f"Template '{args.id}' tidak ditemukan.")
            print(tpl["prompt"])
            return 0
        templates = list_templates()
        if args.json:
            print(json.dumps(templates, indent=2, ensure_ascii=False))
            return 0
        for tpl in templates:
            print(f"- {tpl['id']:<16} [{tpl['category']}] {tpl['title']}: {tpl['description']}")
        return 0

    if args.command == "optimize":
        text = _read_input(args.file)
        result = optimize_prompt(text, role=args.role, output_format=args.format)
        if args.json:
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 0
        cmp = result["comparison"]
        print(
            f"Skor: {cmp['before']['lint']['score']} -> {cmp['after']['lint']['score']} "
            f"({cmp['delta']['score']:+d}) | "
            f"Token: {cmp['before']['stats']['tokens']} -> {cmp['after']['stats']['tokens']}"
        )
        if result["changes"]:
            print("\nPerubahan yang dilakukan:")
            for item in result["changes"]:
                print(f"  - {item}")
        print("\n--- PROMPT HASIL OPTIMASI ---")
        print(result["optimized"])
        return 0

    if args.command == "eval":
        suite = load_eval_suite(args.suite)
        report = run_eval_suite(
            suite,
            provider=args.provider,
            model=args.model,
            base_url=args.base_url,
        )
        if args.json:
            print(json.dumps(report, indent=2, ensure_ascii=False))
        else:
            print(
                f"Eval Suite: {report['suite']} | Provider: {report['provider']} ({report['model']})\n"
                f"Hasil: {report['passed']}/{report['total']} lulus ({report['pass_rate']}%)"
            )
            for case in report["cases"]:
                mark = "PASS" if case["passed"] else "FAIL"
                print(f"  [{mark}] {case['name']}")
                if case["error"]:
                    print(f"         Error: {case['error']}")
                for chk in case["checks"]:
                    if not chk["passed"]:
                        print(f"         Gagal cek {chk['type']}: expected={chk['expected']!r}")
        return 0 if report["failed"] == 0 else 1

    if args.command == "serve":
        serve_workbench(host=args.host, port=args.port, repo_dir=args.repo)
        return 0

    return 1
