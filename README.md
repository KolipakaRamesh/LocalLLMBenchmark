# ⚡ Local LLM Benchmark

> **A structured local benchmarking system for LLMs running via Ollama, with an interactive Streamlit dashboard.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)](https://python.org)
[![Ollama](https://img.shields.io/badge/Ollama-local-green)](https://ollama.ai)
[![Streamlit](https://img.shields.io/badge/UI-Streamlit-red)](https://streamlit.io)

---

## 🎯 Why This Project Matters

In the rapidly evolving AI landscape, **choosing the right LLM for a specific use case is no longer trivial**. Dozens of open-source models now compete on quality, speed, and resource efficiency. Without a reliable way to measure these factors locally, teams are forced to rely on external leaderboards that:

- Don't reflect *your* hardware or inference stack
- Don't measure *your* domain-specific prompts
- Don't account for *your* latency or memory constraints

**Local LLM Benchmark solves this** by giving you a reproducible, hardware-accurate benchmarking framework that runs entirely on your own machine using Ollama — no cloud costs, no API keys, no privacy concerns.

---

## 🧠 What You Learn From This Project

| Concept | What You Practice |
|---|---|
| **Streaming inference** | How LLMs generate tokens incrementally via chunked HTTP |
| **Latency profiling** | Measuring Time to First Token (TTFT) as a real UX signal |
| **Memory profiling** | Using `psutil` to track RSS memory during model inference |
| **Config-driven design** | Separating concerns with YAML config and plain-text prompts |
| **Subprocess orchestration** | Triggering Python processes from a Streamlit UI with live output |
| **Data aggregation** | Averaging per-prompt metrics into model-level summaries |
| **Dashboard design** | Building data-rich UIs with Streamlit charts, tables, and metrics |

---

## 👩‍💻 Why AI Professionals Need This

| Role | How It Helps |
|---|---|
| **ML Engineers** | Baseline inference performance before deploying a model to production |
| **AI Architects** | Make data-driven decisions on which model fits a latency/memory budget |
| **Researchers** | Compare fine-tuned vs base models on custom prompt sets |
| **DevOps / MLOps** | Profile resource consumption to size hardware for self-hosted LLMs |
| **Product Teams** | Understand the user-perceived "snappiness" (TTFT) of different models |
| **Educators** | Demonstrate how LLM speed and quality trade-offs work in practice |

Without a tool like this, teams often guess which model to use, overpay for compute, or ship slow user experiences.

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    User Interface Layer                      │
│                     app.py  (Streamlit)                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐   │
│  │  Run Button  │  │  Bar Charts  │  │  Results Table   │   │
│  └──────┬───────┘  └──────────────┘  └──────────────────┘   │
│         │ subprocess                     ▲ reads JSON         │
└─────────┼──────────────────────────────┼────────────────────┘
          │                              │
          ▼                              │
┌─────────────────────────┐    ┌─────────────────────┐
│   benchmark.py (CLI)    │───▶│  results/results.json│
│  - load config/prompts  │    └─────────────────────┘
│  - iterate models       │
│  - aggregate & save     │
└────────────┬────────────┘
             │ calls
             ▼
┌─────────────────────────┐
│     metrics.py          │
│  - streaming request    │
│  - TTFT detection       │
│  - token counting       │
│  - memory delta (psutil)│
└────────────┬────────────┘
             │ HTTP stream
             ▼
┌─────────────────────────┐
│   Ollama  (local)       │
│  localhost:11434        │
│  /api/generate          │
│  ┌─────┐ ┌──────┐ ┌───┐│
│  │qwen │ │llama │ │phi ││
│  └─────┘ └──────┘ └───┘│
└─────────────────────────┘
             │
        config/models.yaml
        prompts.txt
```

**Data flow:**
1. `benchmark.py` reads models from `config/models.yaml` and prompts from `prompts.txt`
2. For each model × prompt pair, `metrics.py` opens a streaming HTTP connection to Ollama
3. TTFT is stamped at the first token chunk; total time, tokens/sec and memory delta are computed
4. Results are averaged per model and persisted to `results/results.json`
5. `app.py` loads the JSON and renders charts and tables; the Run Benchmark button re-triggers steps 1–4 via subprocess

---

## 🌍 Real-World Use Cases

### 1. Selecting a Model for a Production Chatbot
Before shipping a customer-facing chatbot, benchmark candidate models on your actual question–answer prompts. Pick the model with the best TTFT (snappiest first response) that fits within your server's memory limit.

### 2. Edge & On-Device AI Deployment
For IoT, kiosk, or air-gapped deployments, memory and speed are critical. Use this tool to verify a model runs within the hardware envelope (e.g., < 4 GB RAM, > 20 tok/s).

### 3. Continuous Model Regression Testing
Integrate `benchmark.py` into a CI pipeline. After every model update or Ollama upgrade, run the benchmark and alert if tokens/sec drops below a threshold.

### 4. Fine-Tune Evaluation
Compare a base model vs. your fine-tuned version on the same prompt set. Track whether the fine-tune introduces latency regressions while improving quality.

### 5. Cost Estimation for Cloud Self-Hosting
Use memory and throughput numbers to size GPU instances (e.g., AWS `g4dn`, `p3`) before committing to a deployment contract.

### 6. Educational AI Courses
Demonstrate to students how model size, architecture (Qwen vs. Llama vs. Phi), and quantization affect real-world inference metrics — not just benchmark leaderboard scores.

---

## 📁 Project Structure

```
LocalLLMBenchmarck/
├── benchmark.py          # CLI benchmarking runner
├── metrics.py            # TTFT, tok/s, and memory metrics
├── app.py                # Streamlit dashboard
├── prompts.txt           # Test prompts (one per line)
├── requirements.txt      # Python dependencies
├── config/
│   └── models.yaml       # Models to benchmark
└── results/
    └── results.json      # Auto-generated output with timestamp
```

---

## ⚙️ Setup

```bash
pip install -r requirements.txt
```

Ensure **Ollama** is running at `http://localhost:11434` and pull your models:

```bash
ollama pull qwen2.5:7b
ollama pull llama3.2
ollama pull phi
```

---

## 🚀 Usage

### CLI

```bash
python benchmark.py
```

Prints a comparison table and saves `results/results.json`.

### Dashboard

```bash
streamlit run app.py
# Open http://localhost:8501
```

Click **🚀 Run Benchmark** to trigger a live run from the browser with streaming output.

---

## 📊 How Metrics Are Calculated

All measurements happen inside `metrics.py` using a **streaming HTTP connection** to the Ollama API (`/api/generate` with `stream: true`). Each model is run on every prompt individually and results are averaged.

---

### 1. Time to First Token (TTFT)

```
TTFT = time when first non-empty response chunk arrives − time request was sent
```

- The Ollama stream returns JSON chunks as the model generates tokens
- A `time.perf_counter()` timestamp is captured **before** the HTTP request
- When the **first chunk with a non-empty `response` field** arrives, a second timestamp is taken
- TTFT = difference between these two timestamps (in seconds)
- This measures **perceived latency** — how long a user waits before seeing any output

---

### 2. Tokens per Second

```
tokens_per_sec = number of response chunks received / total_time
```

- Each non-empty `response` field in the stream = 1 token
- Total tokens are counted as chunks arrive
- Divided by total wall-clock time (in seconds)
- Measures **inference throughput** — how fast the model generates output

> **Note:** Ollama streams one token per chunk, so counting chunks is equivalent to counting tokens.

---

### 3. Total Response Time

```
total_time = time stream closed (done=true) − time request was sent
```

- Measured using `time.perf_counter()` start/end across the entire streaming request
- End is recorded when Ollama sends `"done": true` in the final chunk
- Represents the **complete end-to-end latency** for one prompt

---

### 4. Memory Usage (MB)

```
memory_mb = RSS after request − RSS before request
```

- `psutil.Process(os.getpid()).memory_info().rss` is sampled **before** and **after** each streaming call
- RSS (Resident Set Size) = actual physical RAM the Python process is using
- The **delta** is recorded (clamped to 0 if negative due to GC)
- This approximates the memory cost of loading model responses into the Python process

> This is a process-level metric. It does **not** directly measure the GPU/CPU memory Ollama uses to run the model — that memory is held inside the Ollama server process.

---

### 5. Composite Score (0–100)

Used to rank models overall. Each metric is **min-max normalized** across all models to a 0–1 scale, then weighted:

| Metric | Weight | Direction |
|---|---|---|
| Tokens/sec | **40%** | higher = better |
| TTFT (s) | **30%** | lower = better |
| Memory (MB) | **20%** | lower = better |
| Total Time (s) | **10%** | lower = better |

```
score = (norm_high(tok/s) × 0.40
       + norm_low(TTFT)   × 0.30
       + norm_low(memory) × 0.20
       + norm_low(total)  × 0.10) × 100
```

The model with the highest composite score is ranked **#1**. Scores are only meaningful relative to other models in the same run.

---


## 🔧 Configuration

**Add or remove models** — edit `config/models.yaml`:
```yaml
models:
  - qwen2.5:7b
  - llama3.2
  - phi
```

**Change test prompts** — edit `prompts.txt` (one prompt per line):
```
Explain the concept of machine learning in simple terms.
Write a Python function to compute the Fibonacci sequence.
```

---

## 📄 License

MIT — free to use, modify, and distribute.
