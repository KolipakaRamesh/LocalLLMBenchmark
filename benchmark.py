"""
benchmark.py - Main benchmarking runner for Local LLM Benchmark.

Usage:
    python benchmark.py

Reads models from config/models.yaml and prompts from prompts.txt,
runs each model on all prompts via the Ollama API, and saves aggregated
results to results/results.json. Also prints a CLI comparison table.
"""

import json
import os
import sys
import requests
import yaml
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

from metrics import run_streaming_inference, aggregate_metrics

_OLLAMA_BASE = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).parent
CONFIG_PATH = BASE_DIR / "config" / "models.yaml"
PROMPTS_PATH = BASE_DIR / "prompts.txt"
RESULTS_DIR = BASE_DIR / "results"
RESULTS_PATH = RESULTS_DIR / "results.json"


def load_models(config_path: Path) -> list[str]:
    """Load model names from the YAML config file."""
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")
    with open(config_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    models = data.get("models", [])
    if not models:
        raise ValueError("No models defined in config/models.yaml.")
    return models


def load_prompts(prompts_path: Path) -> list[str]:
    """Load non-empty prompt lines from prompts.txt."""
    if not prompts_path.exists():
        raise FileNotFoundError(f"Prompts file not found: {prompts_path}")
    with open(prompts_path, "r", encoding="utf-8") as f:
        prompts = [line.strip() for line in f if line.strip()]
    if not prompts:
        raise ValueError("prompts.txt is empty. Add at least one prompt.")
    return prompts


def get_local_models() -> set[str]:
    """
    Query Ollama /api/tags to get the set of locally available model names.
    Returns an empty set if Ollama is unreachable.
    """
    try:
        resp = requests.get(f"{_OLLAMA_BASE}/api/tags", timeout=5)
        resp.raise_for_status()
        tags = resp.json().get("models", [])
        # Names are like "llama3.2:latest" — keep base name and full name
        names = set()
        for m in tags:
            full = m.get("name", "")
            names.add(full)
            names.add(full.split(":")[0])  # also match without ":latest"
        return names
    except Exception:
        return set()


def check_models_available(models: list[str]) -> list[str]:
    """
    Check which models are locally available via Ollama.
    Returns a filtered list of models that are ready to use.
    Missing models are reported but not auto-pulled.
    """
    print("Checking model availability...", flush=True)
    local = get_local_models()

    if not local:
        print("  WARNING: Could not reach Ollama or no models found.", flush=True)
        print(f"  Ensure Ollama is running at {_OLLAMA_BASE}\n", flush=True)
        return []  # will surface as errors per-prompt

    available = []
    for model in models:
        if model in local or model.split(":")[0] in local:
            print(f"  [OK] {model} - available", flush=True)
            available.append(model)
        else:
            print(f"  [X]  {model} - NOT found locally. Run: ollama pull {model}", flush=True)

    print("", flush=True)
    return available


def benchmark_model(model: str, prompts: list[str]) -> dict:
    """
    Run all prompts against a single model and return aggregated metrics.
    Skips individual prompt failures gracefully.
    """
    per_prompt_results = []
    for idx, prompt in enumerate(prompts, start=1):
        short = f'"{prompt[:60]}..."' if len(prompt) > 60 else f'"{prompt}"'
        print(f"    [{idx}/{len(prompts)}] {short}", flush=True)
        try:
            result = run_streaming_inference(model, prompt)
            per_prompt_results.append(result)
            print(f"           TTFT={result['ttft']}s | tok/s={result['tokens_per_sec']} | mem={result['memory_mb']}MB", flush=True)
        except RuntimeError as exc:
            print(f"           WARNING: Skipping prompt — {exc}", flush=True)

    if not per_prompt_results:
        return {}

    return aggregate_metrics(per_prompt_results)


def save_results(results: dict, path: Path) -> None:
    """Save the results dict to JSON, including a timestamp."""
    path.parent.mkdir(parents=True, exist_ok=True)
    output = {
        "timestamp": datetime.now().isoformat(),
        "results": results,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    print(f"\nResults saved to: {path}")


def print_comparison_table(results: dict) -> None:
    """Print a clean CLI comparison table of benchmark results."""
    if not results:
        print("No results to display.")
        return

    col_w = 18
    headers = ["Model", "Tok/sec", "TTFT (s)", "Total (s)", "Mem (MB)"]
    divider = "-" * (col_w * len(headers) + len(headers) - 1)

    print("\n" + divider)
    print(" | ".join(h.ljust(col_w) for h in headers))
    print(divider)

    for model, metrics in results.items():
        if not metrics:
            row = [model, "N/A", "N/A", "N/A", "N/A"]
        else:
            row = [
                model,
                f"{metrics.get('tokens_per_sec', 0):.2f}",
                f"{metrics.get('ttft', 0):.4f}",
                f"{metrics.get('total_time', 0):.4f}",
                f"{metrics.get('memory_mb', 0):.2f}",
            ]
        print(" | ".join(str(c).ljust(col_w) for c in row))

    print(divider + "\n")


def main() -> None:
    print("=" * 60, flush=True)
    print("  Local LLM Benchmark", flush=True)
    print("=" * 60, flush=True)

    # Load config
    try:
        models = load_models(CONFIG_PATH)
        prompts = load_prompts(PROMPTS_PATH)
    except (FileNotFoundError, ValueError) as exc:
        print(f"ERROR: {exc}", flush=True)
        sys.exit(1)

    print(f"\nModels  : {', '.join(models)}", flush=True)
    print(f"Prompts : {len(prompts)}\n", flush=True)

    # Pre-flight: check which models are locally available
    available_models = check_models_available(models)
    if not available_models:
        print("ERROR: No models are available locally. Pull them with: ollama pull <model>", flush=True)
        sys.exit(1)

    # Run benchmarks only on available models
    all_results: dict[str, dict] = {}

    # Mark unavailable models as empty in results
    for model in models:
        if model not in available_models:
            all_results[model] = {}

    for model in available_models:
        print(f"Benchmarking: {model}", flush=True)
        try:
            metrics = benchmark_model(model, prompts)
            all_results[model] = metrics
            if not metrics:
                print(f"  All prompts failed for model '{model}'. Skipping.\n", flush=True)
        except Exception as exc:
            print(f"  ERROR benchmarking '{model}': {exc}\n", flush=True)
            all_results[model] = {}

    # Output
    print_comparison_table(all_results)
    save_results(all_results, RESULTS_PATH)


if __name__ == "__main__":
    main()
