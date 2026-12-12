# ocr-bench — Agent Instructions

Claude Code, Gemini/agy, and other agents read this file natively. It is the single agent guide for this repo (modeled on `asr-bench/AGENTS.md`).

## Project Purpose

Independent local benchmarking harness for PDF-to-Markdown and OCR engines across six document specialties (`math`, `finance`, `science`, `business`, `diagrams`, `pictures` including image-based cheat sheets) plus a controlled synthetic degradation stress set (150 DPI & 96 DPI + 1.5° skew + noise/JPEG).

- **Repository:** https://github.com/Ryfter/ocr-bench
- **License:** MIT

## Architecture & Plugin Pattern

- **Core stays lightweight and torch-free:** `ocr_bench.py`, `engines/base.py`, `scoring/*` depend only on `pymupdf` and `rapidfuzz` (stdlib fallbacks included). Never import `torch`, `docling`, `paddleocr`, or `marker` at module scope in core.
- **One module per contender:** `engines/<name>.py` subclasses `Engine` in `engines/base.py`; `runners/<name>_runner.py` executes inside its own isolated virtual environment (`<venvs>/<name>`), redirects library stdout noise to stderr, and prints exactly ONE JSON object on stdout.
- **Offline conversions:** Timed engine runs pass `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `HF_DATASETS_OFFLINE=1` (overridable only with `--online` during initial cache warmup) and log the offline flags in `results.json`.
- **VRAM measurement:** `VramMonitor` polls `nvidia-smi` every 250 ms and subtracts the pre-run idle baseline (`peak_vram_delta_mb`).
- **Unified memory (macOS):** `RssMonitor` polls `ps` every 250 ms for the runner process-tree RSS (plus the Ollama server delta for `deepseek-ocr`) into `peak_mem_delta_mb` with `mem_kind: unified-rss`. Not comparable with VRAM; see `docs/METHODOLOGY.md` §4.8.
- **Devices:** `--device cuda|mps|cpu` reaches every runner via `Engine.resolve_device()`. PaddleOCR maps `mps` to CPU. Granite-Docling's `--granite-backend auto|mlx|transformers` is resolved inside the docling venv.
- **Parallel setup scripts:** `scripts/setup_venvs.ps1` and `scripts/setup_venvs.sh` are a parity set (`.parity.json`); record deliberate differences in `docs/PARITY.md`.
- **GROBID scoping:** `GrobidEngine.supports_doc()` returns `True` only for non-synthetic `science` docs; GROBID is scored strictly on scholarly reference extraction and never penalized on general layout tasks.
- **Granite-Docling naming truth:** `granite-docling` targets `ibm-granite/granite-docling-v2-2b` (Granite Docling V2 2B, DocLang); `granite-docling-258m` targets V1 `ibm-granite/granite-docling-258M` (DocTags).

## Strict Public-Repo Hygiene Rules

This repository is going public. Before every commit, verify:
1. **No PDFs** (`*.pdf`) and **no `.gt.txt`** ground-truth dumps in git.
2. **No converted full page text** in git — `checks/*.jsonl` snippets MUST stay `<= 200` characters.
3. **No usernames, hostnames, internal IPs, absolute local paths, or secrets/API keys** anywhere in tracked files. Use CLI args / env vars (`OCR_BENCH_CORPUS`, `OCR_BENCH_RESULTS`, `OCR_BENCH_VENVS`, `OCR_BENCH_TMP`) with relative defaults.
4. **No original corpus filenames** in `corpus-manifest.json` or docs — use anonymous slugs (`math-01`, `pic-01`, etc.) only.

## Stable JSON Schemas (`schema_version: 1`)

- `results/<run-id>/results.json` — run metadata, offline env flags, hardware info, per-engine summary (cold vs warm `s/page`, peak VRAM delta, `fail_empty_rate`), per-doc results.
- `results/<run-id>/scores.json` — weighted leaderboard (`0–100`), per-specialty winners, synthetic degradation (150 vs 96 DPI), scholarly references (`science`), per-doc diagnostics.
- `results/evals.json` — published runs keyed by run id (`hardware_target`, `label`, `run_dir`, `engines`, `corpus.name` / `corpus.version`, `notes`). `evals add` does not rewrite the run. `evals update` replaces only the named engines in that run.
- `results/combined/leaderboard.json` and `SCORESHEET.md` — `evals rebuild`. Stable sort, no clock time, byte-identical on a second run.
- `results/combined/report-data.json` and `results/interactive-report.html` — `report --html`. The JSON is the object embedded in the HTML.

Keep both schemas additive and backward-compatible for future n8n webhook ingestion (see `docs/N8N-WEBHOOK.md`).

## Testing

```bash
pytest -v
```

Unit tests cover text metrics (NED/CER/WER), olmOCR-style unit checks, TEDS-lite table scoring, reference scoring, VRAM delta subtraction, GROBID specialty filtering, and report rendering without requiring a GPU or heavy engine venvs.

| Rule | What enforces it |
|---|---|
| Check snippets stay ≤ 200 characters | `ocr-bench evals validate`, `tests/test_evals.py`, `tests/test_ocr_bench.py` |
| A registered run directory exists and its scores are schema 1 | `ocr-bench evals validate` |
| `evals add` does not rewrite the run; `update` replaces only the named engines | `tests/test_evals.py` |
| Combined rebuild has no clock time and is byte-identical | `tests/test_evals.py` |
| The HTML report has no remote asset URL and cannot be broken out of its script tag by a name | `tests/test_evals.py` |
