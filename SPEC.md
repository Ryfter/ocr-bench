# SPEC — `ocr-bench`

`ocr-bench` is a local, reproducible CLI benchmark for PDF-to-Markdown and OCR engines. It follows the layout and plug-in architecture of [asr-bench](https://github.com/Ryfter/asr-bench). This file states what the harness must do. [`docs/METHODOLOGY.md`](./docs/METHODOLOGY.md) states how it scores.

## CLI

`ocr_bench.py` (installed as `ocr-bench`) has five subcommands:

| Command | Does | Writes |
|---|---|---|
| `run` | Runs engines over a corpus manifest. Captures per-doc Markdown (and per-page text when the engine provides it), cold and warm timing, peak VRAM delta (CUDA) or unified-memory RSS delta (macOS, `mem_kind`), requested and actual device, offline flags, and exit status. | `results/<run-id>/results.json`, `results/<run-id>/outputs/<engine>/` |
| `score` | Computes deterministic metrics (NED, CER, WER, unit checks, TEDS-lite, math, references, synthetic degradation) plus the optional local judge (`--judge`) or stored judge results (`--judge-from`). | `results/<run-id>/scores.json` |
| `report` | Renders the Markdown scoresheet from one run's `scores.json` (`--run`). `report --html` renders the combined offline report from the eval registry. | Markdown: `--out` (default `results/<run-id>/report.md`). HTML: `--out` (default `results/interactive-report.html`) and `--json-out` (default `results/combined/report-data.json`) |
| `evals` | `list`, `add`, `update`, `validate`, `rebuild`. Registers runs by hardware target without moving them. `update` replaces only the named engines in that one run. | `results/evals.json`. `rebuild` writes `results/combined/leaderboard.json` and `results/combined/SCORESHEET.md` |
| `list-engines` | Prints the contender registry. | — |

## Architecture

- **Torch-free core.** `ocr_bench.py`, `engines/*.py`, and `scoring/*` import only the standard library, `pymupdf`, and `rapidfuzz`.
- **One venv per engine.** Each engine runs in `<venvs>/<engine>` through `runners/<engine>_runner.py`. The runner sends library output to stderr and prints exactly one JSON object per document on stdout. Engines that can stay resident run as a persistent worker (one cold document, then warm documents). Engines that reload per document set `reloads_per_doc = True` and report no warm figure.
- **Offline runs.** Every engine subprocess gets `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, and `HF_DATASETS_OFFLINE=1` unless `--online` is passed, and the flags are recorded in `results.json`.
- **Scrubbed environment.** Engine subprocesses inherit only an allow-list of variables (never tokens or API keys). Every cache, temp, and home directory is routed under `--tmp` (env `OCR_BENCH_TMP`, default `./tmp`). Venvs default to `<tmp>/venvs` (env `OCR_BENCH_VENVS`).
- **Paths.** Corpus, results, venvs, and temp come from CLI flags or `OCR_BENCH_*` environment variables with relative defaults (`./corpus`, `./results`, `./tmp`). Error strings are stripped of absolute paths before they are serialized.

## Contenders

| Engine ID | Family / backend | Notes |
|---|---|---|
| `pymupdf4llm` | PyMuPDF4LLM (CPU) | Text-layer baseline. Expected ~0 on image-only PDFs. |
| `docling` | IBM Docling standard pipeline | Layout + TableFormer + OCR |
| `granite-docling` | Docling VLM pipeline, `ibm-granite/granite-docling-v2-2b` | `granite-docling-258m` selects V1 `ibm-granite/granite-docling-258M`. `--granite-backend auto\|mlx\|transformers` (MLX on Apple Silicon). |
| `mineru` | MinerU (`pipeline` or `vlm-transformers`, via `--mineru-backend`) | Per-document CLI. The resolved backend is recorded per document and in `results.json` `config`. |
| `marker` | `marker-pdf` (Surya OCR + layout) | |
| `paddleocr` | PaddleOCR PP-StructureV3 | 50-series GPUs need the CUDA 12.9 Paddle wheel (`scripts/setup_venvs.ps1`). No Metal build: `--device mps` runs it on CPU. |
| `deepseek-ocr` | Ollama `deepseek-ocr:latest` | Renders pages to PNG and prompts the local Ollama server |
| `grobid` | GROBID HTTP service | Scholarly references only. Skips non-science documents. |

## Corpus

- `corpus-manifest.json` (in git): anonymous slugs (`<specialty>-<nn>`, `synth-<specialty>-<dpi>dpi`), specialty, `page_range`, `has_text_layer`, `raw_text_layer_garbled`, `image_ratio`, `bytes`, `sha256`, and relative paths. No original filenames.
- PDFs and synthetic `.gt.txt` ground truth live outside git under `--corpus`.
- `checks/<slug>.jsonl` (in git): unit checks, every string at most 200 characters, with checks on image-only pages tagged `"source": "vlm-proposed"`.

## Artifacts

`results.json` and `scores.json` carry `schema_version: 1`. Changes stay additive and backward compatible ([`docs/N8N-WEBHOOK.md`](./docs/N8N-WEBHOOK.md)). Neither contains converted page text.

## Acceptance checks

- `pytest` passes without a GPU, without engine venvs, and without network access.
- Importing `ocr_bench`, `engines`, or `scoring` imports no torch, docling, paddle, or marker module.
- Every runner prints one parseable JSON object per document. Timeouts kill the runner's whole process tree.
- `report` renders from `scores.json` alone, so a clean clone can regenerate `results/<run-id>/SCORESHEET.md`.
- `evals rebuild` writes the same combined bytes on a second run, with no clock time. `report --html` is one file and does not reference a remote asset.
- Git holds no PDFs, no `.gt.txt`, no converted page text, no original filenames, no usernames, hostnames, private IPs, absolute local paths, or credentials. `checks/*.jsonl` strings stay at most 200 characters (enforced by a unit test).
