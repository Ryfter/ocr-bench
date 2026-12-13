# ocr-bench

`ocr-bench` benchmarks **local PDF-to-Markdown and OCR engines** on your own documents. Each engine runs offline in its own virtual environment. The harness scores outputs with olmOCR-Bench-style unit checks, text similarity, TEDS-lite tables, math matching, scholarly-reference extraction, and an optional local vision-model judge — then reports quality beside **warm latency** and **Total Wall** end-to-end time. The core CLI is torch-free. PDFs never enter git.

[![tests](https://github.com/Ryfter/ocr-bench/actions/workflows/test.yml/badge.svg)](https://github.com/Ryfter/ocr-bench/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
· Modeled on [asr-bench](https://github.com/Ryfter/asr-bench)

**Jump to:** [Install with AI](#install-with-your-ai-assistant) · [Engines tested](#engines--tools-tested) · [Headline leaderboard](#headline-leaderboard-rtx-5090--apple-m4) · [RTX 5090 results](#full-benchmark-1--nvidia-rtx-5090-32-gb) · [Apple M4 results](#full-benchmark-2--apple-m4-24-gb-unified-memory) · [Recommendations](#which-engine-should-i-use) · [Quickstart](#quickstart) · [Docs](#documentation) · [Benchmark suite](#local-ai-benchmark-suite)

| Guide | Link |
|---|---|
| Setup & reproduce | [`docs/RUNNING.md`](./docs/RUNNING.md) |
| Scoring (0–100) | [`docs/METHODOLOGY.md`](./docs/METHODOLOGY.md) |
| Interpretation | [`docs/RECOMMENDATION.md`](./docs/RECOMMENDATION.md) |
| Corpus policy | [`docs/CORPUS.md`](./docs/CORPUS.md) |
| Interactive report | [`results/interactive-report.html`](./results/interactive-report.html) |

## Install with your AI assistant

Paste this prompt into Claude Code, Cursor, Codex, Gemini CLI, or any coding assistant with terminal access to install and smoke-test `ocr-bench` on your machine:

```text
You are installing ocr-bench (https://github.com/Ryfter/ocr-bench). After cloning, follow docs/RUNNING.md for details.

1) Detect hardware: OS (Windows / macOS Apple Silicon / Linux), GPU & VRAM (nvidia-smi) or Apple chip & unified RAM, Python 3.11+, free disk space, and optional tools (ollama, tesseract, docker).

2) Ask before downloading large model caches (often 15–40 GB):
   - Where to clone the repo and set OCR_BENCH_VENVS + OCR_BENCH_TMP (isolated engine venvs + caches).
   - Which engines to install: CUDA GPU → core,pymupdf4llm,docling,granite-docling,marker,mineru,paddleocr; Apple Silicon → same (PaddleOCR is CPU-only on Mac; Granite prefers MLX); CPU-only → start with core,pymupdf4llm,docling. GROBID needs Docker/Java.
   - Path to their test PDFs, or stop after install + unit tests only.

3) Install:
   - git clone https://github.com/Ryfter/ocr-bench && cd ocr-bench
   - python3.11+ -m venv .venv; activate; pip install -e ".[dev]"
   - Verify: pytest -q && ocr-bench --version && ocr-bench list-engines
   - Provision per-engine venvs: scripts/setup_venvs.ps1 (Windows) or scripts/setup_venvs.sh (macOS/Linux) per docs/RUNNING.md

4) If they gave PDFs: warm weights once with ocr-bench run --online, then offline ocr-bench run, ocr-bench score, ocr-bench report → SCORESHEET.md and results/interactive-report.html (ocr-bench report --html).

5) Guardrails: never modify their PDFs; never git-commit PDFs or raw outputs; one venv per engine; end with disk used, what was installed, and exact commands to re-run.
```

### Benchmark pipeline

```mermaid
flowchart LR
  PDF[Your PDF corpus] --> RUN[ocr-bench run offline]
  RUN --> MD[outputs/engine/slug.md]
  MD --> SCORE[ocr-bench score]
  SCORE --> JSON[scores.json]
  JSON --> REP[SCORESHEET.md + interactive HTML]
```

Published runs use the same private **45-document / 423-page** corpus on **`rtx-5090-32gb`** ([`results/p4-full`](./results/p4-full)) and **`apple-m4-24gb`** ([`results/apple-m4-24gb`](./results/apple-m4-24gb)). Machine-readable numbers: [`results/p4-full/scores.json`](./results/p4-full/scores.json), [`results/apple-m4-24gb/scores.json`](./results/apple-m4-24gb/scores.json). Human sheets: [`results/p4-full/SCORESHEET.md`](./results/p4-full/SCORESHEET.md), [`results/apple-m4-24gb/SCORESHEET.md`](./results/apple-m4-24gb/SCORESHEET.md) (§8 cross-hardware). Combined: [`results/combined/SCORESHEET.md`](./results/combined/SCORESHEET.md).

### Interactive report (offline HTML)

Open [`results/interactive-report.html`](./results/interactive-report.html) from disk. The report starts with **hardware winners** per target (overall + specialties) and an interactive **monthly local-vs-cloud cost** calculator driven by measured warm s/page. Filter by hardware target, sort by **Total Wall** or specialty score, and compare engines side by side.

| Leaderboard & scatter | Specialty tab | Degradation / stress |
|---|---|---|
| ![Leaderboard and quality vs warm speed](./docs/assets/report-leaderboard.png) | ![Finance specialty scores](./docs/assets/report-specialty.png) | ![Synthetic degradation view](./docs/assets/report-speed.png) |

## Engines & tools tested

Eight engines are registered in [`engines/__init__.py`](./engines/__init__.py). Names and backends match the published `scores.json` runs below.

| Engine | What we benchmarked | Official links |
|---|---|---|
| <a id="granite-docling-v2-2b"></a>**Granite-Docling V2 2B** | IBM Granite Docling V2 2B via Docling `VlmPipeline` — CUDA/transformers on the 5090 (`ibm-granite/granite-docling-v2-2b`); MLX on Apple M4 (`ibm-granite/granite-docling-v2-2b-mlx`) | [docling-project/docling-ibm-models](https://github.com/docling-project/docling-ibm-models) · [Hugging Face model](https://huggingface.co/ibm-granite/granite-docling-v2-2b) · [Docling](https://github.com/docling-project/docling) |
| <a id="mineru-25"></a>**MinerU 2.5** | OpenDataLab MinerU 2.5 — `mineru-vlm-transformers` (5090) / `mineru-pipeline` on MPS (M4); per-document CLI reloads | [opendatalab/MinerU](https://github.com/opendatalab/MinerU) |
| <a id="marker--surya"></a>**Marker (Surya)** | [marker-pdf](https://github.com/datalab-to/marker) layout pipeline with [Surya](https://github.com/datalab-to/surya) OCR — CUDA on 5090, MPS on M4 | [datalab-to/marker](https://github.com/datalab-to/marker) · [datalab-to/surya](https://github.com/datalab-to/surya) |
| <a id="deepseek-ocr-ollama"></a>**DeepSeek-OCR (Ollama)** | Local `deepseek-ocr:latest` via Ollama (page renders → model) | [deepseek-ai/DeepSeek-OCR](https://github.com/deepseek-ai/DeepSeek-OCR) · [Ollama library](https://ollama.com/library/deepseek-ocr) |
| <a id="paddleocr-pp-structurev3"></a>**PaddleOCR PP-StructureV3** | PaddleOCR v3 document parsing — CUDA on 5090; CPU on M4 (no Metal wheel) | [PaddlePaddle/PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) |
| <a id="docling-standard"></a>**Docling Standard** | IBM Docling standard layout + TableFormer pipeline — CUDA / MPS | [docling-project/docling](https://github.com/docling-project/docling) |
| <a id="pymupdf4llm"></a>**PyMuPDF4LLM** | Born-digital text extraction; on M4, Tesseract backs image-only pages when installed | [pymupdf/RAG](https://github.com/pymupdf/RAG) (PyMuPDF4LLM) · [tesseract-ocr/tesseract](https://github.com/tesseract-ocr/tesseract) |
| <a id="grobid"></a>**GROBID** | References-only TEI bibliographies (`science` docs) — HTTP service | [kermitt2/grobid](https://github.com/kermitt2/grobid) |

## Headline leaderboard (RTX 5090 & Apple M4)

Same corpus, same weights. **Total Wall** is end-to-end engine time for all 45 documents (failures and timeouts included). Warm median is per-page latency after the first cold document.

| Rank | Engine | RTX 5090 overall | Warm s/p (5090) | Total Wall (5090) | Apple M4 overall | Warm s/p (M4) | Total Wall (M4) |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | [Granite-Docling V2 2B](#granite-docling-v2-2b) | **83.5** | 9.42s | 1h 31m | **87.5** | 22.81s | 2h 42m |
| 2 | [MinerU 2.5](#mineru-25) | **83.0** | — | 20m 25s | **81.5** | — | 11m 47s |
| 3 | [Marker (Surya)](#marker--surya) | **80.2** | 0.66s | 5m 24s | **78.7** | 0.26s | 1m 46s |
| 4 | [DeepSeek-OCR](#deepseek-ocr-ollama) | **76.7** | 1.54s | 11m 34s | **76.8** | 13.28s | 1h 35m |
| 5 | [PaddleOCR PP-StructureV3](#paddleocr-pp-structurev3) | **70.8** | 1.16s | 10m 44s | **69.2** | 26.63s | 7h 26m |
| 6 | [Docling Standard](#docling-standard) | **70.7** | 0.57s | 3m 39s | **70.5** | 2.57s | 11m 25s |
| 7 | [PyMuPDF4LLM](#pymupdf4llm) | **48.9 †** | 0.57s | 4m 24s | **71.7 ‡** | 0.39s | 3m 0s |
| — | [GROBID](#grobid) | refs only | 0.12s | 11s | not run | — | — |

† RTX 5090 PyMuPDF4LLM without Tesseract on image-only pages (**44.4%** fail/empty, **0.0%** synthetic OCR). ‡ Apple M4 PyMuPDF4LLM with Tesseract via default `use_ocr=True` (**0.0%** fail/empty, **67.5%** synthetic OCR) — not the same baseline; see [caveats](#known-caveats) and [`results/apple-m4-24gb/SCORESHEET.md` §8](./results/apple-m4-24gb/SCORESHEET.md).

> **RTX 5090 vs Apple M4 (quick takeaways).** **Granite-Docling** scores **87.5** on M4 vs **83.5** on the 5090 (MLX, **0%** fail/empty vs **6.7%** on cheat sheets). **Marker** finishes the full corpus in **1m 46s** on M4 vs **5m 24s** on the 5090 (**0.26s** vs **0.66s** warm median s/p). **PyMuPDF4LLM** jumps **48.9 → 71.7** overall on the Mac because Tesseract OCR’d scans (**93.9** on `finance`). **PaddleOCR** is **7h 26m** on M4 CPU vs **10m 44s** on 5090 CUDA (**26.63s** vs **1.16s** warm s/p). Full cross-hardware notes: [`results/apple-m4-24gb/SCORESHEET.md` §8](./results/apple-m4-24gb/SCORESHEET.md).

## Full Benchmark 1 — NVIDIA RTX 5090 (32 GB)

**Run:** `p4-full` · **Hardware:** NVIDIA GeForce RTX 5090 (32607 MiB) · **Source:** [`results/p4-full/scores.json`](./results/p4-full/scores.json), [`results/p4-full/SCORESHEET.md`](./results/p4-full/SCORESHEET.md)

### Overall component breakdown

| Rank | Engine | Overall | Checks | Synth OCR | Text sim | Struct/Math | Judge | Fail/Empty | Total Wall |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **Granite-Docling V2 2B** | **83.5** | 80.0% | 85.8% | 81.1% | 91.6% | 77.6% | 6.7% | 1h 31m |
| 2 | MinerU 2.5 | 83.0 | 82.3% | 82.9% | 82.0% | 90.8% | 67.3% | 0.0% | 20m 25s |
| 3 | Marker (Surya) | 80.2 | 84.6% | 84.4% | 81.0% | 63.4% | 70.4% | 0.0% | 5m 24s |
| 4 | DeepSeek-OCR (Ollama) | 76.7 | 83.9% | 76.6% | 74.6% | 49.2% | 84.8% | 0.0% | 11m 34s |
| 5 | PaddleOCR PP-StructureV3 | 70.8 | 63.1% | 74.9% | 73.4% | 84.7% | 50.6% | 0.0% | 10m 44s |
| 6 | Docling Standard | 70.7 | 73.9% | 77.2% | 80.0% | 41.1% | 62.6% | 0.0% | 3m 39s |
| 7 | PyMuPDF4LLM (CPU baseline) | 48.9 | 58.5% | 0.0% | 83.9% | 48.3% | 58.7% | 44.4% | 4m 24s |
| ref-only | GROBID (Science Refs) | references only | 0.0% | — | 6.6% | 0.0% | 4.2% | 33.3% | 11s |

> **Check scope:** MinerU wrote no per-page output in this run, so its unit checks were scored against the whole document (`check_scope: document`). Other engines are per-page. See [`docs/METHODOLOGY.md`](./docs/METHODOLOGY.md).

### Winner per specialty

`pictures` = image cheat sheets and visual layouts. GROBID is scored only under scholarly references.

| Specialty | Winner | `granite-docling` | `mineru` | `marker` | `deepseek-ocr` | `paddleocr` | `docling` | `pymupdf4llm` |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `math` | **granite-docling** (90.8) | 90.8 | 87.0 | 70.9 | 83.5 | 74.7 | 60.5 | 50.7 |
| `finance` | **granite-docling** (92.7) | 92.7 | 90.8 | 90.3 | 67.8 | 72.5 | 80.8 | 76.5 |
| `science` | **mineru** (87.2) | 81.0 | 87.2 | 86.0 | 78.6 | 79.5 | 77.6 | 64.3 |
| `business` | **granite-docling** (89.5) | 89.5 | 84.1 | 87.8 | 87.6 | 70.3 | 77.2 | 51.1 |
| `diagrams` | **granite-docling** (81.1) | 81.1 | 67.4 | 74.9 | 66.3 | 48.1 | 58.7 | 47.4 |
| `pictures` | **mineru** (68.8) | 47.8 | 68.8 | 65.2 | 66.3 | 58.7 | 62.3 | 19.8 |

| Cross-cutting set | Winner | Score |
|---|---|---|
| Synthetic stress (150 + 96 DPI image-only) | **granite-docling** | **85.8%** synth OCR sim |
| Scholarly references (`science`, 4 docs) | **mineru** | **86.6%** ref score |

### Synthetic stress (150 DPI + 96 DPI, skew/noise/JPEG)

| Engine | 150 DPI Sim% | 96 DPI Sim% | Degradation Δ (96−150) |
|---|---:|---:|---:|
| PyMuPDF4LLM (CPU baseline) | 0.0% | 0.0% | +0.0 pts |
| Docling Standard | 77.3% | 77.0% | -0.3 pts |
| Marker (Surya) | 84.5% | 84.2% | -0.3 pts |
| DeepSeek-OCR (Ollama) | 76.4% | 76.9% | +0.5 pts |
| Granite-Docling V2 2B | 86.2% | 85.5% | -0.7 pts |
| MinerU 2.5 | 83.2% | 82.7% | -0.6 pts |
| PaddleOCR PP-StructureV3 | 75.6% | 74.2% | -1.4 pts |

### Scholarly references (`science` docs, 4 scored)

| Engine | Ref Score% | Count Recall% | Anchor Fidelity% |
|---|---:|---:|---:|
| MinerU 2.5 | 86.6% | 94.0% | 83.3% |
| PaddleOCR PP-StructureV3 | 74.5% | 70.7% | 76.1% |
| GROBID (Science Refs) | 67.7% | 94.0% | 56.5% |
| Marker (Surya) | 52.6% | 52.6% | 52.5% |
| Docling Standard | 47.0% | 51.9% | 44.9% |
| DeepSeek-OCR (Ollama) | 46.9% | 58.1% | 42.1% |
| Granite-Docling V2 2B | 42.0% | 53.3% | 37.2% |

### Speed & peak VRAM Δ

End-to-end s/p = `total_wall_sec / total_pages` (includes failures; Granite includes two **900 s** timeouts).

| Engine | Warm median s/p | End-to-end s/p | Cold s/p | Total Wall | Peak VRAM Δ |
|---|---:|---:|---:|---:|---:|
| Granite-Docling V2 2B | 9.42s | 13.05s | 10.51s | 1h 31m | +29455 MB |
| MinerU 2.5 | — | 2.90s | 4.18s | 20m 25s | +11170 MB |
| Marker (Surya) | 0.66s | 0.77s | 1.64s | 5m 24s | +2 MB |
| DeepSeek-OCR (Ollama) | 1.54s | 1.64s | 2.30s | 11m 34s | +16844 MB |
| PaddleOCR PP-StructureV3 | 1.16s | 1.52s | 4.98s | 10m 44s | +29965 MB |
| Docling Standard | 0.57s | 0.52s | 2.46s | 3m 39s | +10925 MB |
| PyMuPDF4LLM (CPU baseline) | 0.57s | 0.62s | 0.76s | 4m 24s | +7059 MB |
| GROBID (Science Refs) (6 science docs) | 0.12s | 0.14s | 0.26s | 11s | +1 MB |

## Full Benchmark 2 — Apple M4 (24 GB unified memory)

**Run:** `apple-m4-24gb` · **Hardware:** Apple M4, 24 GB unified, macOS · **Source:** [`results/apple-m4-24gb/scores.json`](./results/apple-m4-24gb/scores.json), [`results/apple-m4-24gb/SCORESHEET.md`](./results/apple-m4-24gb/SCORESHEET.md)

Seven of eight engines ran on the Mac. **GROBID was not run** (no Java/Docker/service). The VLM judge (`gemma4:26b`) ran on the 5090 box over the network with the same settings as `p4-full` — judge scores are comparable; judge time is excluded from speed columns. See [`results/apple-m4-24gb/BLOCKERS.md`](./results/apple-m4-24gb/BLOCKERS.md).

### Overall component breakdown

| Rank | Engine | Overall | Checks | Synth OCR | Text sim | Struct/Math | Judge | Fail/Empty | Total Wall |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **Granite-Docling V2 2B** | **87.5** | 87.7% | 85.9% | 83.3% | 91.6% | 84.0% | 0.0% | 2h 42m |
| 2 | MinerU 2.5 | 81.5 | 80.8% | 80.9% | 80.1% | 90.4% | 65.1% | 0.0% | 11m 47s |
| 3 | Marker (Surya) | 78.7 | 81.5% | 84.4% | 81.5% | 58.6% | 72.5% | 0.0% | 1m 46s |
| 4 | DeepSeek-OCR (Ollama) | 76.8 | 83.9% | 77.0% | 74.6% | 49.2% | 84.4% | 0.0% | 1h 35m |
| 5 | PyMuPDF4LLM (CPU baseline) | 71.7 | 76.1% | 67.5% | 82.6% | 48.3% | 69.0% | 0.0% | 3m 0s |
| 6 | Docling Standard | 70.5 | 73.9% | 76.7% | 80.0% | 41.1% | 61.7% | 0.0% | 11m 25s |
| 7 | PaddleOCR PP-StructureV3 | 69.2 | 60.8% | 74.7% | 71.8% | 84.9% | 46.6% | 4.4% | 7h 26m |

### Winner per specialty

On M4, **Granite-Docling** leads **four of six** specialties (`math`, `business`, `diagrams`, `pictures`). **PyMuPDF4LLM** wins **`finance`** (Tesseract). **MinerU** wins **`science`**.

| Specialty | Winner | `granite-docling` | `mineru` | `marker` | `deepseek-ocr` | `pymupdf4llm` | `docling` | `paddleocr` |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `math` | **granite-docling** (90.8) | 90.8 | 86.5 | 66.7 | 83.5 | 64.3 | 60.0 | 74.8 |
| `finance` | **pymupdf4llm** (93.9) | 92.7 | 89.6 | 90.8 | 67.8 | 93.9 | 80.8 | 72.4 |
| `science` | **mineru** (88.6) | 80.9 | 88.6 | 86.1 | 78.6 | 87.4 | 77.1 | 79.2 |
| `business` | **granite-docling** (89.5) | 89.5 | 83.9 | 87.8 | 87.3 | 68.6 | 77.2 | 70.3 |
| `diagrams` | **granite-docling** (81.3) | 81.3 | 66.6 | 71.0 | 66.6 | 63.3 | 58.7 | 47.6 |
| `pictures` | **granite-docling** (75.5) | 75.5 | 60.1 | 65.5 | 66.3 | 56.0 | 62.3 | 46.9 |

| Cross-cutting set | Winner | Score |
|---|---|---|
| Synthetic stress (150 + 96 DPI image-only) | **granite-docling** | **85.9%** synth OCR sim |
| Scholarly references (`science`, 4 docs) | **mineru** | **86.6%** ref score |

### Synthetic stress

| Engine | 150 DPI Sim% | 96 DPI Sim% | Degradation Δ (96−150) |
|---|---:|---:|---:|
| PyMuPDF4LLM (CPU baseline) | 66.4% | 68.6% | +2.3 pts |
| DeepSeek-OCR (Ollama) | 76.7% | 77.4% | +0.7 pts |
| Docling Standard | 77.5% | 75.9% | -1.5 pts |
| Granite-Docling V2 2B | 86.2% | 85.7% | -0.5 pts |
| Marker (Surya) | 84.5% | 84.2% | -0.3 pts |
| MinerU 2.5 | 80.3% | 81.5% | +1.2 pts |
| PaddleOCR PP-StructureV3 | 75.6% | 73.8% | -1.8 pts |

### Scholarly references

| Engine | Ref Score% | Count Recall% | Anchor Fidelity% |
|---|---:|---:|---:|
| MinerU 2.5 | 86.6% | 94.0% | 83.3% |
| PaddleOCR PP-StructureV3 | 75.1% | 71.3% | 76.7% |
| Marker (Surya) | 52.6% | 52.6% | 52.5% |
| Docling Standard | 47.0% | 51.9% | 44.9% |
| DeepSeek-OCR (Ollama) | 46.9% | 58.1% | 42.1% |
| Granite-Docling V2 2B | 42.0% | 53.3% | 37.2% |

### Speed & peak RSS Δ

**Peak RSS Δ** is the runner process tree’s peak resident memory on unified memory (plus Ollama server growth for DeepSeek-OCR). It is **not** comparable 1:1 with CUDA **VRAM Δ** — compare RSS only across engines on the same Mac.

| Engine | Warm median s/p | End-to-end s/p | Cold s/p | Total Wall | Peak RSS Δ |
|---|---:|---:|---:|---:|---:|
| Granite-Docling V2 2B | 22.81s | 23.01s | 26.05s | 2h 42m | +5499 MB (RSS) |
| MinerU 2.5 | — | 1.67s | 1.42s | 11m 47s | +5482 MB (RSS) |
| Marker (Surya) | 0.26s | 0.25s | 0.40s | 1m 46s | +2459 MB (RSS) |
| DeepSeek-OCR (Ollama) | 13.28s | 13.56s | 11.53s | 1h 35m | +3159 MB (RSS) |
| PyMuPDF4LLM (CPU baseline) | 0.39s | 0.43s | 0.16s | 3m 0s | +2336 MB (RSS) |
| Docling Standard | 2.57s | 1.62s | 1.02s | 11m 25s | +6214 MB (RSS) |
| PaddleOCR PP-StructureV3 | 26.63s | 63.32s | 40.23s | 7h 26m | +18608 MB (RSS) |

## Which engine should I use?

Pick by **hardware** and **document type**. Numbers below are from the published dual-hardware runs (45 docs / 423 pages).

### NVIDIA CUDA GPU (RTX-class)

- **Best overall quality when latency is acceptable:** [**Granite-Docling V2 2B**](#granite-docling-v2-2b) — **83.5** overall, **91.6%** struct/math, wins **`math`**, **`finance`**, **`business`**, **`diagrams`**; budget **~9.4 s/p** warm and **1h 31m** total wall (+29455 MB VRAM Δ).
- **Near-tied quality, far less time/VRAM:** [**MinerU 2.5**](#mineru-25) — **83.0** overall, **0%** fail/empty, **20m 25s** wall; best **`science`** (**87.2**) and **`pictures`** (**68.8**); confirm per-page output or use `--mineru-per-page` for page-scoped checks.
- **Fast default GPU path:** [**Marker (Surya)**](#marker--surya) — **80.2** at **0.66 s/p** warm (**5m 24s** wall), highest check pass rate (**84.6%**); weak math struct (**63.4%**).
- **Fast tables, no math LaTeX:** [**Docling Standard**](#docling-standard) — **70.7**, **0.57 s/p**, **3m 39s** wall, **0%** fail/empty.
- **Bibliographies inside full-doc pipelines:** MinerU (**86.6%** ref score). For refs-only, run [**GROBID**](#grobid) (**67.7%** ref score on 5090).

### Apple Silicon (M-series unified memory)

- **Highest quality on the Mac:** [**Granite-Docling V2 2B** (MLX)](#granite-docling-v2-2b) — **87.5** overall, **0%** fail/empty, leads **four specialties**; **22.81 s/p** warm, **2h 42m** wall (~+5499 MB RSS).
- **Best speed/quality balance:** [**Marker (Surya) MPS**](#marker--surya) — **78.7** overall, **0.26 s/p** warm, **1m 46s** wall (~+2459 MB RSS).
- **Finance-first local pass:** [**PyMuPDF4LLM + Tesseract**](#pymupdf4llm) — **71.7** overall, **93.9** on `finance`, **0.39 s/p**, **3m 0s** wall; scores are **not** comparable to the 5090 **48.9** baseline without matching OCR settings.
- **Science & references:** [**MinerU 2.5**](#mineru-25) — **88.6** `science`, **86.6%** refs (**11m 47s** wall).
- **Avoid defaulting to PaddleOCR on the Mac** unless you need its struct/math profile — **7h 26m** wall, **26.63 s/p**, **+18608 MB** RSS, **4.4%** fail/empty on `pic-06` / `pic-08`.
- **Offload to CUDA** for PaddleOCR throughput, large DeepSeek-OCR batches, or **GROBID** (not run on M4).

### CPU-only born-digital PDFs

- [**PyMuPDF4LLM**](#pymupdf4llm) extracts the text layer with no GPU. On scans it returns empty unless Tesseract (or another OCR path) is available — expect **~0%** synthetic OCR without OCR, as on the 5090 run (**48.9** overall, **44.4%** fail/empty).

### Academic bibliographies

- **Inside full-document conversion:** [**MinerU 2.5**](#mineru-25) — **86.6%** ref score (count recall **94.0%**, anchor fidelity **83.3%**) on both hardware targets scored.
- **References-only TEI:** [**GROBID**](#grobid) on a running service — **67.7%** ref score on `p4-full` (5090 only in this publish). GROBID’s count recall matches MinerU; anchor fidelity is lower.

Deeper interpretation: [`docs/RECOMMENDATION.md`](./docs/RECOMMENDATION.md).

## Quickstart

Requires **Python 3.11+**. The core install pulls only `pymupdf` and `rapidfuzz`. Full machine setup (venv isolation, offline runs, scoring, reports) is in [`docs/RUNNING.md`](./docs/RUNNING.md).

```bash
git clone https://github.com/Ryfter/ocr-bench && cd ocr-bench
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

pytest -q                    # unit tests, no GPU or engine venvs needed
ocr-bench --version
ocr-bench list-engines
```

Each engine needs its own venv at `<venvs>/<engine-id>/` (`bin/python` or `Scripts\python.exe`). On Windows, `scripts/setup_venvs.ps1` builds them and keeps every package and model cache inside one temp root:

```powershell
.\scripts\setup_venvs.ps1 -TempRoot $env:OCR_BENCH_TMP -Engines core,pymupdf4llm,docling,marker,mineru,paddleocr -CudaIndex cu128
```

On macOS or Linux, `scripts/setup_venvs.sh` does the same (venv root `$OCR_BENCH_VENVS`, default `./tmp/venvs`). It also builds a `core` venv with the repo installed and pytest:

```bash
bash scripts/setup_venvs.sh --engines core,pymupdf4llm,docling,marker,mineru,paddleocr
```

Each engine installs independently. The script prints one `setup <engine>: ok|FAILED` line per engine and exits with the number of failures. `--dry-run` prints the commands without running them. How the two scripts differ is in [`docs/PARITY.md`](./docs/PARITY.md).

Run, score, report. Paths come from flags or `OCR_BENCH_CORPUS`, `OCR_BENCH_RESULTS`, `OCR_BENCH_VENVS`, `OCR_BENCH_TMP`:

```bash
# Convert. Offline by default. Add --online only for a first run that must download weights.
ocr-bench run --corpus "$OCR_BENCH_CORPUS" --results ./results --tmp "$OCR_BENCH_TMP" \
  --engines pymupdf4llm,docling --run-id demo

# Score. Add --judge for the local Ollama vision judge (gemma4:26b).
ocr-bench score --run ./results/demo --corpus "$OCR_BENCH_CORPUS"

# Render the scoresheet (stdout and file)
ocr-bench report --run ./results/demo --out ./results/demo/SCORESHEET.md
```

Useful flags: `--smoke` (first three docs, `pymupdf4llm,docling`, no synthetic stress — quick hardware check), `--device cuda|mps|cpu` (default `mps` on Apple Silicon, else `cuda`), `--docs math-01,fin-02` (subset), `--merge` (add or replace one engine in an existing `results.json`), `--judge-from <scores.json>` (rescore without new judge calls), `--check-scope document`, `--granite-backend auto|mlx|transformers`, `--mineru-per-page`.

Raw Markdown stays in `results/<run-id>/outputs/` and is git-ignored. A published run commits `scores.json` and `SCORESHEET.md`.

## Evals registry

`results/evals.json` (`schema_version` 1) is the list of published runs. Each eval is keyed by its run id (`p4-full`) and records:

| Field | Meaning |
|---|---|
| `hardware_target` | Stable id, such as `rtx-5090-32gb` or `apple-m4-24gb` |
| `label` | Human label, such as `RTX 5090 32 GB` |
| `run_dir` | Relative path `results/<id>` |
| `engines` | Engine ids recorded at `add` or `update` |
| `corpus.name` / `corpus.version` | From `corpus-manifest.json`. Version is `corpus_version`, or the trailing `-vN` on `corpus_name` |
| `notes` | Optional text |

`ocr-bench evals add` reads the run and the manifest. It does not move or rewrite that run's files. Adding the same run id or the same `hardware_target` again fails and leaves the registry untouched.

```bash
ocr-bench evals list
ocr-bench evals add --run results/p4-full --target rtx-5090-32gb --label "RTX 5090 32 GB"
ocr-bench evals update --run results/p4-full --engines marker,docling --from results/refresh/scores.json
ocr-bench evals validate
ocr-bench evals rebuild
ocr-bench report --html
# optional paths (these are the defaults)
ocr-bench report --html --out results/interactive-report.html --json-out results/combined/report-data.json
```

`evals rebuild` writes `results/combined/leaderboard.json` and `results/combined/SCORESHEET.md`. Rows are sorted by target id, then by score. Neither file contains a clock time, so running rebuild again writes the same bytes. `report --html` reads the same registered runs and writes the HTML plus `results/combined/report-data.json`. That JSON is the object the page embeds.

`evals validate` checks three things: every registered `run_dir` exists and its `scores.json` is schema 1, every manifest doc's checks file exists and every `checks/*.jsonl` slug is in the manifest, and every string in those checks is at most 200 characters.

`evals list` prints one row per eval. The engine column is read from the current `scores.json` when that file is present.

### Add a new engine run

Score the engine into the run you want to publish, then rebuild. `--merge` keeps the other engines in that run's `results.json`. `--judge-from` reuses judge rows so you do not call the judge again.

```bash
ocr-bench run --merge --engines myengine --run-id p4-full --corpus "$OCR_BENCH_CORPUS" --results ./results
ocr-bench score --run results/p4-full --corpus "$OCR_BENCH_CORPUS" --judge-from results/p4-full/scores.json
ocr-bench evals rebuild
ocr-bench report --html
```

If the new scores live in a different directory, splice only those engines into the registered run. Other engines in that run, and every other target, stay as they are:

```bash
ocr-bench evals update --run results/p4-full --engines myengine --from results/myengine-only/scores.json
ocr-bench evals rebuild
```

### Add a new hardware target

Keep the old run where it is. Register the new directory under a new target id. `add` will not rewrite `results/p4-full`.

```bash
ocr-bench evals add --run results/apple-m4-24gb --target apple-m4-24gb --label "Apple M4 24 GB"
ocr-bench evals rebuild
ocr-bench report --html
```

The report's target filter lists **Both** plus each label. The comparison table's speed ratio is warm seconds per page on the first target id divided by the second. Target ids are sorted, so for these two it is `apple-m4-24gb/rtx-5090-32gb`. Below 1 means the first id is faster.

### Add corpus documents and checks

1. Add a `docs` entry to `corpus-manifest.json` with an anonymous slug (`math-06`, not the original filename).
2. Add `checks/<slug>.jsonl`. Every string in a check, including `text`, `before`, `after`, and `latex`, must be at most 200 characters.
3. `ocr-bench evals validate`
4. Rescore with the previous judge file: `ocr-bench score --run results/<id> --corpus "$OCR_BENCH_CORPUS" --judge-from results/<id>/scores.json`
5. `ocr-bench evals rebuild` and `ocr-bench report --html`

### Refresh an engine or a document

```bash
ocr-bench run --merge --engines marker --docs math-01 --run-id p4-full --corpus "$OCR_BENCH_CORPUS" --results ./results
ocr-bench score --run results/p4-full --corpus "$OCR_BENCH_CORPUS" --judge-from results/p4-full/scores.json
ocr-bench evals rebuild && ocr-bench report --html
```

To copy one engine out of a separate scores file instead of rescoring in place, use `evals update --engines marker --from <that scores.json>`.

### Atomic writes

`evals.json`, `results/combined/*`, the HTML report, and the `scores.json` rewritten by `evals update` are written to a temporary file in the same directory and renamed into place.

### `report-data.json`

`schema_version` 1. Keys, in the shape the page uses:

- `targets[]`: `eval_id`, `hardware_target`, `label`, `run_dir`, `corpus` (`name`, `version`), `notes`
- `specialties`: `math`, `finance`, `science`, `business`, `diagrams`, `pictures`, `degraded`, `refs`
- `rows[]`: one engine on one target. Includes `overall_score`, `warm_s_per_page`, `specialty_scores`, `degraded` (`sim_150dpi`, `sim_96dpi`, `degradation_delta`), `refs`, `components`, and `docs[]` (slug, specialty, and numeric metrics only — not the judge blob)
- `comparisons[]`: one object per engine. `targets[]` holds `overall_score` and `warm_s_per_page` for each registered target. `speed_ratio` is `warm(first target id) / warm(second target id)`. `speed_ratio_of` is those two ids joined by `/`. The ratio is null when either warm time is missing.

The page embeds that JSON in a `script type="application/json"` tag. `<` in the JSON is escaped so a value cannot close the script. The page builds the table, the scatter plot, and the drill-down with `textContent`. The scatter is warm seconds per page on a log x-axis against overall score, one point per engine per target. Specialty tabs switch the table's score column and hide synthetic pages; the degraded tab shows those pages. Ratios stored from 0 to 1 are shown as percents, and degradation delta is shown in percentage points. A references-only or not-run engine is labeled in the table. The target filter limits the table, the scatter, and the engine drill to that hardware. Open the file from disk; there is no stylesheet or script URL.

## Apple Silicon

The harness runs on an Apple Silicon Mac (developed on an M4 with 24 GB of unified memory). The CUDA path is unchanged. Build the venvs with `scripts/setup_venvs.sh` (above), then run with `--device mps`, which is the default on Apple Silicon:

```bash
OCR_BENCH_VENVS=./tmp/venvs bash scripts/setup_venvs.sh --engines core,pymupdf4llm,docling,marker,mineru,paddleocr
ocr-bench run --corpus "$OCR_BENCH_CORPUS" --engines pymupdf4llm,docling,granite-docling --run-id m4-demo
```

| Engine | What runs on Apple Silicon | `device` recorded |
|---|---|---|
| `pymupdf4llm` | CPU, as everywhere | `cpu` |
| `docling` | Docling standard pipeline with `AcceleratorDevice.MPS` | `mps` |
| `granite-docling` | `--granite-backend auto` (default) picks **MLX** when `mlx-vlm` is installed in the docling venv: Docling's VlmPipeline on the MLX framework with `ibm-granite/granite-docling-v2-2b-mlx`. `--granite-backend transformers` uses Transformers on MPS instead. `--granite-backend mlx` fails if MLX is unavailable rather than silently falling back. | `mps` |
| `marker` | `TORCH_DEVICE=mps` | `mps` |
| `mineru` | MinerU CLI with `-d mps` (pipeline backend) | `mps` |
| `paddleocr` | **CPU.** PaddlePaddle has no Metal build, so an `mps` request runs on CPU and the engine's notes say so. | `cpu` |
| `deepseek-ocr` | Unchanged: the local Ollama server picks its own accelerator | `ollama-managed` |
| `grobid` | Unchanged: GROBID HTTP service | `cpu` |

- **Backend in results.** Each engine records `device_requested` and `device` in `results.json`. Granite-Docling's `backend` names the framework and model it actually used (`docling-vlm-mlx:ibm-granite/granite-docling-v2-2b-mlx` or `docling-vlm:ibm-granite/granite-docling-v2-2b`).
- **Memory.** macOS has no `nvidia-smi`. Runs record `peak_mem_delta_mb` with `mem_kind: "unified-rss"`: the peak resident memory of the runner's process tree, plus the Ollama server's growth for `deepseek-ocr`. That figure is **not comparable 1:1 with a CUDA VRAM delta**. Compare it only between engines on the same Mac. See [METHODOLOGY §4.8](./docs/METHODOLOGY.md#48-reliability-speed-memory). On CUDA machines, `peak_vram_delta_mb` is unchanged and `peak_mem_delta_mb` mirrors it with `mem_kind: "cuda-vram"`.
- **Hardware info.** `results.json` records the chip (`sysctl machdep.cpu.brand_string`), total memory, OS version, and platform. It never records hostname or username.
- **Weights.** Runs are offline by default. Warm the caches once with `--online` (the MLX build of Granite-Docling is a separate download from the Transformers build).
- **MinerU per-page.** `--mineru-per-page` calls the MinerU CLI once per page so per-page checks apply. It is much slower (models reload per page), and it falls back to whole-document conversion when the installed CLI has no `--start`/`--end` flags. See [METHODOLOGY §4.2](./docs/METHODOLOGY.md#42-unit-checks-olmocr-bench-style).
- **Shared memory.** Heavy engines share RAM with everything else on the Mac. Close other model-serving apps before a timed run, or memory pressure will skew both latency and RSS.

## Add an engine

An engine is one adapter, one runner, and one registry row. The core never imports the engine's libraries.

**1. Adapter:** `engines/myengine.py`

```python
from engines.base import Engine


class MyEngine(Engine):
    name = "myengine"
    venv_name = "myengine"              # resolved as <venvs>/myengine/{bin/python,Scripts/python.exe}
    runner_script = "myengine_runner.py"
    # reloads_per_doc = True            # set if the engine is a per-document CLI (no warm timing)
    # def supports_doc(self, doc): ...  # restrict scope, as GROBID does for science docs
```

**2. Runner:** `runners/myengine_runner.py` runs inside the engine's venv. `run_worker_or_oneshot` handles the worker loop and keeps library chatter off stdout, so the harness gets exactly one JSON object per document.

```python
import argparse, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from runners._common import configure_utf8, run_worker_or_oneshot, write_markdown


def main() -> None:
    configure_utf8()
    ap = argparse.ArgumentParser()
    for flag in ("--pdf", "--out", "--device"):
        ap.add_argument(flag, default=None)
    ap.add_argument("--worker", action="store_true")
    ap.add_argument("--timeout", type=int, default=None)
    args = ap.parse_args()
    model = {}

    def convert_one(pdf_path, out_path, timeout_sec):
        t0 = time.perf_counter()
        if not model:
            import myengine                   # heavy import happens once, inside the venv
            model["m"] = myengine.load(device=args.device)
        pages = model["m"].convert(pdf_path)  # list of per-page Markdown strings
        chars = write_markdown(out_path, "\n\n".join(pages), pages=pages)  # pages= enables per-page checks
        return {"ok": True, "pages": len(pages), "chars": chars,
                "elapsed_sec": round(time.perf_counter() - t0, 3),
                "version": getattr(myengine, "__version__", ""), "backend": "myengine", "metadata": {}}

    run_worker_or_oneshot(args, convert_one)


if __name__ == "__main__":
    main()
```

**3. Registry:** add `"myengine": MyEngine()` to `ENGINES` in `engines/__init__.py`, and a row to `CONTENDERS` in `ocr_bench.py`:

```python
"myengine": {"id": "myengine", "engine": "myengine", "display": "My Engine",
             "backend": "myengine", "notes": "What it is and what it is for."},
```

**4. Test:** add a unit test in `tests/test_ocr_bench.py` for anything engine-specific the adapter decides (argv it builds, docs it skips, how it parses output). Then provision `<venvs>/myengine`, download weights once with `--online`, and run with `--engines myengine --merge` to add it to an existing run.

Pass `pages=` to `write_markdown` whenever the engine can attribute text to pages. Without it, checks fall back to whole-document scope and the scoresheet says so.

## Corpus policy

- **PDFs are never committed.** `.gitignore` blocks `*.pdf`, `*.gt.txt`, `corpus/`, and raw outputs.
- **What is in git:** [`corpus-manifest.json`](./corpus-manifest.json), with anonymous slugs (`math-01`, `pic-07`, `synth-fina-96dpi`), specialty, page range, text-layer flags, byte size, and **SHA-256** for each PDF. Also `checks/<slug>.jsonl`, unit checks whose strings are at most 200 characters.
- **Checks precedence.** When a repo `checks/<slug>.jsonl` exists, it is used instead of the same slug in your corpus's `checks/` folder. To score against your own checks, pass `ocr-bench score --checks-dir <dir>`.
- **Bring your own corpus.** Point `--corpus` at a folder holding `corpus-manifest.json` plus the PDFs at each entry's `pdf_relpath`. Verify your copy against the manifest hashes before comparing numbers with `p4-full`. The `p4-full` documents themselves are not redistributed. Composition and the synthetic recipe are in [`docs/CORPUS.md`](./docs/CORPUS.md).
## Known caveats

Covers **both** published hardware targets (`p4-full`, `apple-m4-24gb`). Your corpus will rank engines differently — that is why the harness exists.

### RTX 5090 (`p4-full`)

- **Granite-Docling:** **900 s** caps on `pic-03` / `pic-05`; `pic-08` `VlmPipeline` crash — **6.7%** fail/empty.
- **PyMuPDF4LLM:** **44.4%** fail/empty on image-only docs; **0.0%** synthetic OCR (no Tesseract on that box).
- **MinerU:** document-scoped checks (no per-page output in this run); per-doc model reload — no warm median.
- **Marker VRAM:** **+2 MB** Δ is idle-band noise, not a measured working set.
- **GROBID:** empty/`500` on `sci-05` / `sci-06` — scored on 4/6 science docs.

### Apple M4 (`apple-m4-24gb`)

- **PyMuPDF4LLM + Tesseract** inflates overall vs the 5090 CPU-only baseline (**71.7** vs **48.9**).
- **PaddleOCR CPU:** **7h 26m** wall; fail/empty on **`pic-06`**, **`pic-08`** (**4.4%**).
- **GROBID:** not run (see [`BLOCKERS.md`](./results/apple-m4-24gb/BLOCKERS.md)).
- **Judge** ran remotely on the 5090; conversion timings are still local M4.

### Both

- **MinerU check scope** and the original 50.8 false negative are documented in [`docs/RECOMMENDATION.md#the-mineru-finding`](./docs/RECOMMENDATION.md#the-mineru-finding).
- **PaddleOCR on RTX 50-series** needs PaddlePaddle’s CUDA 12.9 wheel (see `scripts/setup_venvs.ps1`).

## Documentation

- [docs/RUNNING.md](./docs/RUNNING.md) — prerequisites, venv setup, offline flow, HTML report
- [docs/METHODOLOGY.md](./docs/METHODOLOGY.md) — formulas, Total Wall, memory metrics
- [docs/RECOMMENDATION.md](./docs/RECOMMENDATION.md) — how to read `p4-full`
- [docs/CORPUS.md](./docs/CORPUS.md) — corpus composition & synthetic recipe
- [docs/N8N-WEBHOOK.md](./docs/N8N-WEBHOOK.md) — `results.json` / `scores.json` contract
- [SPEC.md](./SPEC.md) · [AGENTS.md](./AGENTS.md)

<!-- local-ai-benchmark-suite:start -->
## Local AI Benchmark Suite

Part of a three-repo suite for benchmarking local AI models on your own hardware and your own files:

| Repo | What it benchmarks |
|---|---|
| **[ocr-bench](https://github.com/Ryfter/ocr-bench)** | Local OCR & PDF-to-Markdown: benchmarks local PDF-to-Markdown and OCR engines on your own documents, scoring quality (unit checks, text similarity, tables, math, scholarly references, optional VLM judge) alongside warm latency, Total Wall, and VRAM/RSS. |
| **[asr-bench](https://github.com/Ryfter/asr-bench)** | Local Speech-to-Text (ASR): benchmarks local speech recognition models on your own audio files with CLI execution and Markdown scorecards. |
| **[bench-gauntlet](https://github.com/Ryfter/bench-gauntlet)** | Local LLMs: standalone, privacy-aware benchmarking harness for OpenAI-compatible endpoints that empirically rates which local LLM is best at which job and at what resource cost on your hardware. |
<!-- local-ai-benchmark-suite:end -->

## License

MIT — see [LICENSE](./LICENSE). Engine libraries and model weights keep their own licenses.
