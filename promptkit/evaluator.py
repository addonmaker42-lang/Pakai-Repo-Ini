"""Runner evaluasi prompt (eval) tanpa dependensi eksternal.

Mendukung:
- Mode lokal/offline (`provider="local"`) untuk menguji render template, lint gate, dan sample output.
- Mode Ollama (`provider="ollama"`) ke `http://localhost:11434/api/chat`.
- Mode OpenAI-compatible (`provider="openai"`) memakai env `OPENAI_API_KEY` dan optional `base_url`.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .linter import lint_prompt
from .tokenizer import estimate_tokens

RunnerFn = Callable[[str, Dict[str, Any]], str]


def _render_template(template: str, variables: Dict[str, Any]) -> str:
    rendered = template
    for key, value in variables.items():
        rendered = rendered.replace(f"{{{{{key}}}}}", str(value))
    return rendered


def _check_assertions(output: str, prompt: str, assertions: Dict[str, Any]) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []

    for needle in assertions.get("contains", []) or []:
        ok = str(needle).lower() in output.lower()
        results.append({"type": "contains", "expected": needle, "passed": ok})

    for needle in assertions.get("not_contains", []) or []:
        ok = str(needle).lower() not in output.lower()
        results.append({"type": "not_contains", "expected": needle, "passed": ok})

    for pattern in assertions.get("regex", []) or []:
        ok = bool(re.search(str(pattern), output, re.IGNORECASE | re.MULTILINE))
        results.append({"type": "regex", "expected": pattern, "passed": ok})

    if assertions.get("json_valid"):
        try:
            json.loads(output)
            ok = True
        except Exception:
            ok = False
        results.append({"type": "json_valid", "expected": True, "passed": ok})

    if "max_tokens" in assertions and assertions["max_tokens"] is not None:
        limit = int(assertions["max_tokens"])
        actual = estimate_tokens(output)
        results.append({"type": "max_tokens", "expected": limit, "actual": actual, "passed": actual <= limit})

    if "lint_min_score" in assertions and assertions["lint_min_score"] is not None:
        min_score = int(assertions["lint_min_score"])
        actual_score = int(lint_prompt(prompt)["score"])
        results.append(
            {"type": "lint_min_score", "expected": min_score, "actual": actual_score, "passed": actual_score >= min_score}
        )

    return results


def _call_ollama(prompt: str, model: str, base_url: str, timeout: int) -> str:
    url = base_url.rstrip("/") + "/api/chat"
    payload = json.dumps(
        {"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False}
    ).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return str(data.get("message", {}).get("content", ""))


def _call_openai_compat(prompt: str, model: str, base_url: str, api_key: str, timeout: int) -> str:
    url = base_url.rstrip("/") + "/chat/completions"
    payload = json.dumps(
        {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0}
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    choices = data.get("choices") or []
    if not choices:
        return ""
    return str(choices[0].get("message", {}).get("content", ""))


def run_eval_suite(
    suite: Dict[str, Any],
    *,
    provider: str = "local",
    model: str = "gpt-4o-mini",
    base_url: Optional[str] = None,
    timeout: int = 45,
    custom_runner: Optional[RunnerFn] = None,
) -> Dict[str, Any]:
    """Jalankan seluruh kasus uji pada suite evaluasi prompt."""
    base_prompt = str(suite.get("prompt", ""))
    cases = suite.get("cases") or []
    case_results: List[Dict[str, Any]] = []

    api_key = os.environ.get("OPENAI_API_KEY", "")
    if provider == "openai" and custom_runner is None and not api_key:
        raise RuntimeError("OPENAI_API_KEY belum diset di environment untuk provider 'openai'.")

    for idx, case in enumerate(cases, start=1):
        case_name = str(case.get("name") or f"case-{idx}")
        variables = case.get("vars") or {}
        prompt_text = str(case.get("prompt") or _render_template(base_prompt, variables))
        assertions = case.get("assert") or {}
        error_msg: Optional[str] = None

        try:
            if custom_runner is not None:
                output = custom_runner(prompt_text, case)
            elif provider == "local":
                output = str(case.get("sample_output", ""))
            elif provider == "ollama":
                output = _call_ollama(prompt_text, model, base_url or "http://127.0.0.1:11434", timeout)
            elif provider == "openai":
                output = _call_openai_compat(
                    prompt_text,
                    model,
                    base_url or "https://api.openai.com/v1",
                    api_key,
                    timeout,
                )
            else:
                raise ValueError(f"Provider tidak dikenal: {provider}")
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
            output = ""
            error_msg = str(exc)

        checks = _check_assertions(output, prompt_text, assertions)
        passed = error_msg is None and all(c["passed"] for c in checks)

        case_results.append(
            {
                "name": case_name,
                "passed": passed,
                "error": error_msg,
                "prompt_tokens": estimate_tokens(prompt_text),
                "output_tokens": estimate_tokens(output),
                "checks": checks,
            }
        )

    total = len(case_results)
    passed_count = sum(1 for c in case_results if c["passed"])
    return {
        "suite": suite.get("name", "unnamed-suite"),
        "provider": provider,
        "model": model if provider != "local" else "local-mock",
        "total": total,
        "passed": passed_count,
        "failed": total - passed_count,
        "pass_rate": round((passed_count / total) * 100, 1) if total else 0.0,
        "cases": case_results,
    }


def load_eval_suite(path: str | Path) -> Dict[str, Any]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("File eval suite harus berupa objek JSON.")
    return data
