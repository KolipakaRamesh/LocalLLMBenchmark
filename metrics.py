"""
metrics.py - Metric calculations for LLM benchmarking.

Provides functions to measure:
- Time to First Token (TTFT) using streaming responses
- Tokens per second
- Memory usage (RSS) via psutil
"""

import time
import json
import os

import requests
import psutil
from dotenv import load_dotenv

load_dotenv()  # loads .env from project root (silently ignored if absent)

_OLLAMA_BASE = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_API_URL = f"{_OLLAMA_BASE}/api/generate"
REQUEST_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "120"))


def get_memory_mb() -> float:
    """Return the current process memory usage in MB (RSS)."""
    process = psutil.Process(os.getpid())
    return process.memory_info().rss / (1024 * 1024)


def run_streaming_inference(model: str, prompt: str) -> dict:
    """
    Run a single streaming inference call against the Ollama API.

    Returns a dict containing:
        - ttft (float): Time to First Token in seconds
        - total_time (float): Total response time in seconds
        - tokens_per_sec (float): Estimated tokens generated per second
        - memory_mb (float): Memory consumed during the request (delta)
    """
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": True,
    }

    mem_before = get_memory_mb()
    start_time = time.perf_counter()
    ttft = None
    token_count = 0

    try:
        with requests.post(
            OLLAMA_API_URL,
            json=payload,
            stream=True,
            timeout=REQUEST_TIMEOUT,
        ) as response:
            response.raise_for_status()

            for raw_line in response.iter_lines():
                if not raw_line:
                    continue

                try:
                    chunk = json.loads(raw_line)
                except json.JSONDecodeError:
                    continue

                # The first non-empty response token marks TTFT
                if ttft is None and chunk.get("response"):
                    ttft = time.perf_counter() - start_time

                if chunk.get("response"):
                    token_count += 1

                if chunk.get("done", False):
                    break

    except requests.exceptions.ConnectionError:
        raise RuntimeError(
            f"Cannot connect to Ollama at {OLLAMA_API_URL}. "
            "Ensure Ollama is running."
        )
    except requests.exceptions.Timeout:
        raise RuntimeError(
            f"Request timed out after {REQUEST_TIMEOUT}s for model '{model}'."
        )
    except requests.exceptions.HTTPError as exc:
        raise RuntimeError(
            f"Ollama API returned an error for model '{model}': {exc}"
        )

    total_time = time.perf_counter() - start_time
    mem_after = get_memory_mb()

    tokens_per_sec = token_count / total_time if total_time > 0 else 0.0
    memory_delta = max(mem_after - mem_before, 0.0)

    return {
        "ttft": round(ttft if ttft is not None else total_time, 4),
        "total_time": round(total_time, 4),
        "tokens_per_sec": round(tokens_per_sec, 4),
        "memory_mb": round(memory_delta, 4),
    }


def aggregate_metrics(raw_results: list[dict]) -> dict:
    """
    Aggregate a list of per-prompt metric dicts into a single summary
    by averaging each numeric field.
    """
    if not raw_results:
        return {}

    keys = raw_results[0].keys()
    averaged = {}
    for key in keys:
        values = [r[key] for r in raw_results if key in r]
        averaged[key] = round(sum(values) / len(values), 4) if values else 0.0

    return averaged
