"""Katalog model AI populer beserta context window dan referensi harga API (USD per 1M token)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict, List


@dataclass(frozen=True)
class ModelSpec:
    id: str
    name: str
    provider: str
    context_window: int
    input_per_1m: float
    output_per_1m: float
    notes: str = ""

    def estimate_cost(self, input_tokens: int, output_tokens: int = 500) -> Dict[str, float]:
        input_cost = (max(0, input_tokens) / 1_000_000) * self.input_per_1m
        output_cost = (max(0, output_tokens) / 1_000_000) * self.output_per_1m
        total = input_cost + output_cost
        return {
            "input_cost_usd": round(input_cost, 6),
            "output_cost_usd": round(output_cost, 6),
            "total_cost_usd": round(total, 6),
            "per_1k_requests_usd": round(total * 1_000, 4),
            "per_100k_requests_usd": round(total * 100_000, 2),
        }

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


# Referensi harga indikatif (USD / 1M token) — dapat berbeda dari tarif terbaru masing-masing provider.
MODEL_CATALOG: List[ModelSpec] = [
    ModelSpec(
        id="gpt-4o",
        name="GPT-4o",
        provider="OpenAI",
        context_window=128_000,
        input_per_1m=2.50,
        output_per_1m=10.00,
        notes="Multimodal serbaguna dengan kualitas penalaran tinggi.",
    ),
    ModelSpec(
        id="gpt-4o-mini",
        name="GPT-4o mini",
        provider="OpenAI",
        context_window=128_000,
        input_per_1m=0.15,
        output_per_1m=0.60,
        notes="Cepat dan sangat hemat untuk klasifikasi, ekstraksi, dan chat.",
    ),
    ModelSpec(
        id="claude-sonnet-4",
        name="Claude Sonnet 4",
        provider="Anthropic",
        context_window=200_000,
        input_per_1m=3.00,
        output_per_1m=15.00,
        notes="Kuat untuk coding kompleks, analisis dokumen, dan penulisan.",
    ),
    ModelSpec(
        id="claude-haiku-3.5",
        name="Claude 3.5 Haiku",
        provider="Anthropic",
        context_window=200_000,
        input_per_1m=0.80,
        output_per_1m=4.00,
        notes="Responsif dengan context window besar untuk beban tinggi.",
    ),
    ModelSpec(
        id="gemini-2.5-flash",
        name="Gemini 2.5 Flash",
        provider="Google",
        context_window=1_000_000,
        input_per_1m=0.30,
        output_per_1m=2.50,
        notes="Sangat cepat dan context window 1M token untuk repo/dokumen besar.",
    ),
    ModelSpec(
        id="gemini-2.5-pro",
        name="Gemini 2.5 Pro",
        provider="Google",
        context_window=1_000_000,
        input_per_1m=1.25,
        output_per_1m=10.00,
        notes="Penalaran mendalam dengan context window 1M token.",
    ),
    ModelSpec(
        id="deepseek-v3",
        name="DeepSeek V3",
        provider="DeepSeek",
        context_window=128_000,
        input_per_1m=0.27,
        output_per_1m=1.10,
        notes="Rasio kualitas-harga sangat baik untuk tugas coding dan teks.",
    ),
    ModelSpec(
        id="llama-3.3-70b",
        name="Llama 3.3 70B (API)",
        provider="Meta / Host",
        context_window=128_000,
        input_per_1m=0.59,
        output_per_1m=0.79,
        notes="Open-weights populer, bisa juga dijalankan self-hosted.",
    ),
]


def get_model(model_id: str) -> ModelSpec | None:
    target = model_id.strip().lower()
    for model in MODEL_CATALOG:
        if model.id.lower() == target or model.name.lower() == target:
            return model
    return None


def estimate_all_models(input_tokens: int, output_tokens: int = 500) -> List[Dict[str, object]]:
    results: List[Dict[str, object]] = []
    for model in MODEL_CATALOG:
        cost = model.estimate_cost(input_tokens, output_tokens)
        usage_pct = round(((input_tokens + output_tokens) / model.context_window) * 100, 2)
        fits = (input_tokens + output_tokens) <= model.context_window
        results.append(
            {
                **model.to_dict(),
                **cost,
                "context_usage_pct": usage_pct,
                "fits_context": fits,
                "remaining_tokens": max(0, model.context_window - input_tokens - output_tokens),
            }
        )
    results.sort(key=lambda item: float(item["total_cost_usd"]))
    return results
