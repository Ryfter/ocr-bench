# Running ocr-bench

Copy-paste instructions for reproducing the harness on your own corpus and hardware. For formulas and scoring rules see [`METHODOLOGY.md`](./METHODOLOGY.md). For interpreting published numbers see [`RECOMMENDATION.md`](./RECOMMENDATION.md) and the committed scoresheets under `results/`.

## Prerequisites

| Requirement | Notes |
|---|---|
| **Python 3.11+** | Core CLI is torch-free; engine venvs often use 3.12 via `uv`. |
| **`uv` or `pip`** | `scripts/setup_venvs.sh` uses `uv pip install` when `uv` is on `PATH`. |
| **NVIDIA CUDA (optional)** | RTX-class GPU with a PaddlePaddle wheel matching your CUDA (see `setup_venvs.sh --cuda-index`). |
| **Apple Silicon macOS (optional)** | MPS/MLX backends; unified-memory RSS reporting instead of VRAM delta. |
| **Ollama (optional)** | Local `deepseek-ocr` engine and optional VLM judge (`gemma4:26b`). |
| **Docker or Java (optional)** | GROBID scholarly reference extraction only. |

Environment variables used throughout:

| Variable | Default | Purpose |
|---|---|---|
| `OCR_BENCH_CORPUS` | — | Folder with `corpus-manifest.json` and PDF paths |
| `OCR_BENCH_RESULTS` | `./results` | Run outputs |
| `OCR_BENCH_VENVS` | `./tmp/venvs` | Per-engine virtualenv root |
| `OCR_BENCH_TMP` | `./tmp` | Caches and temp files |
| `OCR_BENCH_OFFLINE` | `1` in timed runs | Blocks network model downloads during conversion |

## One-time setup

```bash
git clone https://github.com/Ryfter/ocr-bench.git
cd ocr-bench
python3.11 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest -q                   # no GPU or engine venvs required
```

### Isolated engine virtualenvs

Each engine imports heavy dependencies (Torch, Docling, Marker, MinerU, Paddle). They **must not** share one environment. The setup script creates `<OCR_BENCH_VENVS>/<engine-id>/` with its own `bin/python`.

```bash
# Linux + CUDA (example: all conversion engines used in published runs)
OCR_BENCH_VENVS=./tmp/venvs OCR_BENCH_TMP=./tmp \
  bash scripts/setup_venvs.sh --engines core,pymupdf4llm,docling,granite-docling,marker,mineru,paddleocr

# Apple Silicon (same script; MPS wheels, MLX for Granite when installed)
OCR_BENCH_VENVS=./tmp/venvs bash scripts/setup_venvs.sh \
  --engines core,pymupdf4llm,docling,granite-docling,marker,mineru,paddleocr
```

**PaddleOCR:** the venv installs `paddleocr[doc-parser]`, which pulls `paddlex[ocr]` for PP-StructureV3. Weights land under `$OCR_BENCH_TMP/caches` and `$PADDLE_PDX_CACHE_HOME` (see script exports).

**DeepSeek-OCR and GROBID** reuse the **core** venv; DeepSeek calls your Ollama server, GROBID calls an HTTP service.

```mermaid
flowchart LR
  subgraph core_venv [core venv]
    CLI[ocr-bench CLI]
    DS[deepseek-ocr adapter]
    GR[grobid adapter]
  end
  subgraph isolated [one venv per engine]
    PM[pymupdf4llm]
    DC[docling]
    GD[granite-docling]
    MK[marker]
    MU[mineru]
    PO[paddleocr]
  end
  CLI --> PM
  CLI --> DC
  CLI --> GD
  CLI --> MK
  CLI --> MU
  CLI --> PO
  CLI --> DS
  CLI --> GR
```

Windows: `scripts/setup_venvs.ps1` mirrors the bash script (`docs/PARITY.md` lists intentional differences).

## Corpus preparation

PDFs are **never** committed. You provide:

1. `corpus-manifest.json` (see the repo template) with anonymous slugs, SHA-256 hashes, specialties, page ranges.
2. PDF files at each manifest `pdf_relpath`.
3. `checks/<slug>.jsonl` unit tests (strings ≤ 200 characters).

Synthetic stress documents (image-only, skewed scans at 150 DPI and 96 DPI) can be generated with the corpus tooling described in [`CORPUS.md`](./CORPUS.md). Born-digital checks are derived from the text layer; image-only checks may be tagged `"source": "vlm-proposed"`.

Verify your copy before comparing to published runs:

```bash
ocr-bench evals validate   # after registering evals, or validate manifest + checks only
```

## Execution: online warmup, then offline timed run

**Step 1 — warmup (downloads weights):** run once per machine with network allowed.

```bash
ocr-bench run --online --corpus "$OCR_BENCH_CORPUS" --engines docling,marker \
  --run-id warmup --docs math-01
```

**Step 2 — offline timed run:** `OCR_BENCH_OFFLINE=1` is set by the runner during normal `run` (and recorded in `results.json` / `scores.json`).

```bash
ocr-bench run --corpus "$OCR_BENCH_CORPUS" --results ./results \
  --engines pymupdf4llm,docling,granite-docling,marker,mineru,paddleocr,deepseek-ocr \
  --run-id my-run \
  --device cuda          # or mps on Apple Silicon; see README Apple table
```

### Quick smoke test

Before a full corpus run, verify venvs and hardware on a tiny slice:

```bash
ocr-bench run --smoke --online --corpus "$OCR_BENCH_CORPUS" --results ./results
```

`--smoke` selects the **first three** real corpus documents (override with `--max-docs`), runs **`pymupdf4llm` and `docling`** unless you pass `--engines`, skips synthetic stress PDFs, and defaults `--run-id` to `YYYYMMDD-smoke`. Then score and open the per-run sheet as usual.

Useful flags:

- `--merge` — add/replace engines in an existing `results.json`.
- `--smoke` — fast subset for first-time setup (see above).
- `--docs slug1,slug2` — subset for debugging.
- `--mineru-per-page` — per-page MinerU CLI for check scope (much slower; see METHODOLOGY §4.2).
- `--granite-backend auto|mlx|transformers` — Granite-Docling backend selection on Mac.

```mermaid
flowchart TD
  A[setup_venvs.sh] --> B[run --online warmup]
  B --> C[run offline timed]
  C --> D[outputs/engine/slug.md]
  D --> E[score]
  E --> F[scores.json]
  F --> G[report SCORESHEET.md]
  F --> H[evals rebuild + report --html]
```

## Scoring

```bash
# Deterministic metrics only (no judge calls)
ocr-bench score --run results/my-run --corpus "$OCR_BENCH_CORPUS"

# With local Ollama judge (gemma4:26b vision)
ocr-bench score --run results/my-run --corpus "$OCR_BENCH_CORPUS" --judge

# Reuse judge scores from a prior scores.json (no new model calls)
ocr-bench score --run results/my-run --corpus "$OCR_BENCH_CORPUS" \
  --judge-from results/my-run/scores.json
```

Remote judge (conversion on Mac, judge on a GPU box) is supported by pointing Ollama at the remote host; document the endpoint in run notes. Judge time is excluded from `total_wall_sec`.

## Reports

Per-run Markdown (from `scores.json` only — does not re-run engines):

```bash
ocr-bench report --run results/my-run --out results/my-run/SCORESHEET.md
```

Combined hardware comparison:

```bash
ocr-bench evals add --run results/p4-full --target rtx-5090-32gb --label "RTX 5090 32 GB"
ocr-bench evals add --run results/apple-m4-24gb --target apple-m4-24gb --label "Apple M4 24 GB"
ocr-bench evals rebuild
ocr-bench report --html --out results/interactive-report.html \
  --json-out results/combined/report-data.json
```

Open `results/interactive-report.html` from disk; it embeds JSON and does not fetch the network.

At the top, **My local stack / hardware winners** summarizes the best overall engine and specialty leaders on each registered hardware target (CUDA VRAM deltas and Apple Silicon RSS are labeled separately). The **Monthly local vs cloud cost** block uses measured warm seconds per page from the registry: enter PDF pages per month and edit reference assumptions for cloud OCR pricing ($/1,000 pages), system wattage, and $/kWh to see estimated processing time, local electricity cost, cloud cost, and savings. Those dollar rates are editable reference values, not live vendor quotes.

## Troubleshooting

| Symptom | Likely cause | What to do |
|---|---|---|
| PaddleOCR hangs on first run | `paddlex[ocr]` downloading | Warm up with `--online`; set `PADDLE_PDX_CACHE_HOME` per `setup_venvs.sh` |
| MinerU checks look document-scoped | No per-page output | `--mineru-per-page` if CLI supports `--start`/`--end` |
| GROBID 500 / connection refused | Java/Docker service down | Start GROBID on `:8070` or skip `--engines grobid` |
| Apple RSS huge vs CUDA VRAM low | Different memory semantics | Compare RSS only on the same Mac; see METHODOLOGY §4.8 |
| Empty PyMuPDF4LLM on scans | No Tesseract / `use_ocr=False` | Install Tesseract if you want OCR baseline on image pages |
| `OCR_BENCH_OFFLINE` errors | Missing cached weights | Re-run one `--online` document for that engine |

## Sanity checks before publishing numbers

```bash
pytest -q
bash -n scripts/setup_venvs.sh
ocr-bench evals validate
```

Keep hardware target ids stable (`rtx-5090-32gb`, `apple-m4-24gb`) when registering evals so combined reports line up with the README.