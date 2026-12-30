"""Perbandingan dua versi prompt (token, biaya, kualitas lint, dan diff baris)."""

from __future__ import annotations

import difflib
from typing import Dict, List

from .linter import lint_prompt
from .models import get_model
from .tokenizer import analyze_text_stats


def diff_prompts(
    before: str,
    after: str,
    model_id: str = "gpt-4o",
    output_tokens: int = 500,
) -> Dict[str, object]:
    stats_before = analyze_text_stats(before)
    stats_after = analyze_text_stats(after)
    lint_before = lint_prompt(before)
    lint_after = lint_prompt(after)

    model = get_model(model_id)
    cost_before = model.estimate_cost(int(stats_before["tokens"]), output_tokens) if model else None
    cost_after = model.estimate_cost(int(stats_after["tokens"]), output_tokens) if model else None

    diff_lines = list(
        difflib.unified_diff(
            before.splitlines(),
            after.splitlines(),
            fromfile="v1 (sebelum)",
            tofile="v2 (sesudah)",
            lineterm="",
        )
    )

    tokens_delta = int(stats_after["tokens"]) - int(stats_before["tokens"])
    tokens_delta_pct = (
        round((tokens_delta / int(stats_before["tokens"])) * 100, 1)
        if int(stats_before["tokens"]) > 0
        else 0.0
    )
    score_delta = int(lint_after["score"]) - int(lint_before["score"])

    cost_delta_usd = (
        round(cost_after["total_cost_usd"] - cost_before["total_cost_usd"], 6)
        if (cost_before and cost_after)
        else 0.0
    )

    structured_diff: List[Dict[str, str]] = []
    for line in diff_lines:
        if line.startswith(("---", "+++")):
            kind = "meta"
        elif line.startswith("@@"):
            kind = "hunk"
        elif line.startswith("+"):
            kind = "add"
        elif line.startswith("-"):
            kind = "remove"
        else:
            kind = "context"
        structured_diff.append({"kind": kind, "text": line})

    return {
        "before": {"stats": stats_before, "lint": lint_before, "cost": cost_before},
        "after": {"stats": stats_after, "lint": lint_after, "cost": cost_after},
        "delta": {
            "tokens": tokens_delta,
            "tokens_pct": tokens_delta_pct,
            "words": int(stats_after["words"]) - int(stats_before["words"]),
            "score": score_delta,
            "cost_usd": cost_delta_usd,
            "model_id": model.id if model else model_id,
        },
        "unified_diff": "\n".join(diff_lines),
        "diff_lines": structured_diff,
    }
