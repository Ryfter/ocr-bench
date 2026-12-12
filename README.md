# ocr-bench

`ocr-bench` benchmarks local PDF-to-Markdown and OCR engines on **your own documents**. Each engine runs offline in its own virtual environment. The harness scores outputs with olmOCR-Bench-style unit checks, text similarity, TEDS-lite tables, math matching, scholarly-reference extraction, and an optional local vision-model judge, then reports quality beside **warm latency** and **Total Wall** end-to-end time. The core CLI is torch-free. PDFs never enter git.

[![tests](https://github.com/Ryfter/ocr-bench/actions/workflows/test.yml/badge.svg)](https://github.com/Ryfter/ocr-bench/actions/workflows/test.yml) · License: [MIT](./LICENSE) · Modeled on [asr-bench](https://github.com/Ryfter/asr-bench)

**Docs:** [`docs/RUNNING.md`](./docs/RUNNING.md) (setup & reproduce) · [`docs/METHODOLOGY.md`](./docs/METHODOLOGY.md) (0–100 scoring) · [`docs/RECOMMENDATION.md`](./docs/RECOMMENDATION.md) · [`docs/CORPUS.md`](./docs/CORPUS.md) · [`results/interactive-report.html`](./results/interactive-report.html) (offline UI)

### Benchmark pipeline

```mermaid
flowchart LR
  PDF[Your PDF corpus] --> RUN[ocr-bench run offline]
  RUN --> MD[outputs/engine/slug.md]
  MD --> SCORE[ocr-bench score]
  SCORE --> JSON[scores.json]
  JSON --> REP[SCORESHEET.md + interactive HTML]
```

Published runs use the same private 45-document corpus (423 pages) on **`rtx-5090-32gb`** (`results/p4-full`) and **`apple-m4-24gb`** (`results/apple-m4-24gb`). Full per-target sheets: [`results/p4-full/SCORESHEET.md`](./results/p4-full/SCORESHEET.md), [`results/apple-m4-24gb/SCORESHEET.md`](./results/apple-m4-24gb/SCORESHEET.md) (§8 compares both). Combined leaderboard: [`results/combined/SCORESHEET.md`](./results/combined/SCORESHEET.md).

### Interactive report (offline HTML)

Open [`results/interactive-report.html`](./results/interactive-report.html) from disk. Filter by hardware target, sort by **Total Wall** or specialty score, and compare engines side by side.

| Leaderboard & scatter | Specialty tab | Degradation / stress |
|---|---|---|
| ![Leaderboard and quality vs warm speed](./docs/assets/report-leaderboard.png) | ![Finance specialty scores](./docs/assets/report-specialty.png) | ![Synthetic degradation view](./docs/assets/report-speed.png) |

## Leaderboards (quality + Total Wall)

| Rank | Engine | RTX 5090 overall | Total Wall (5090) | Apple M4 overall | Total Wall (M4) |
|---:|---|---:|---:|---:|---:|
| 1 | Granite-Docling V2 2B | **83.5** | 1h 31m | **87.5** | 2h 42m |
| 2 | MinerU 2.5 | **83.0** | 20m 25s | 81.5 | 11m 47s |
| 3 | Marker (Surya) | 80.2 | 5m 24s | 78.7 | **1m 46s** |
| 4 | DeepSeek-OCR (Ollama) | 76.7 | 11m 34s | 76.8 | 1h 35m |
| 5 | PaddleOCR PP-StructureV3 | 70.8 | 10m 44s | 69.2 | 7h 26m |
| 6 | Docling standard | 70.7 | 3m 39s | 70.5 | 11m 25m |
| 7 | PyMuPDF4LLM | 48.9 † | 4m 24s | 71.7 ‡ | 3m 0s |
| — | GROBID | refs only | 11s | not run | — |

† 5090 run without Tesseract on image-only pages (44.4% fail/empty). ‡ M4 run with Tesseract via `use_ocr=True` (0% fail/empty). See [`results/apple-m4-24gb/SCORESHEET.md` §8](./results/apple-m4-24gb/SCORESHEET.md).

## Results detail: `p4-full` (RTX 5090 32 GB)

Interpretation and caveats: [`docs/RECOMMENDATION.md`](./docs/RECOMMENDATION.md).

| Rank | Engine | Overall | Checks | Synth OCR | Text sim | Struct/Math | Judge | Fail/Empty | Total Wall |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Granite-Docling V2 2B | **83.5** | 80.0% | 85.8% | 81.1% | 91.6% | 77.6% | 6.7% | 1h 31m |
| 2 | MinerU 2.5 (`vlm-transformers`) | **83.0** | 82.3%\* | 82.9% | 82.0% | 90.8% | 67.3% | 0.0% | 20m 25s |
| 3 | Marker (Surya) | **80.2** | 84.6% | 84.4% | 81.0% | 63.4% | 70.4% | 0.0% | 5m 24s |
| 4 | DeepSeek-OCR (Ollama) | **76.7** | 83.9% | 76.6% | 74.6% | 49.2% | 84.8% | 0.0% | 11m 34s |
| 5 | PaddleOCR PP-StructureV3 | **70.8** | 63.1% | 74.9% | 73.4% | 84.7% | 50.6% | 0.0% | 10m 44s |
| 6 | Docling standard | **70.7** | 73.9% | 77.2% | 80.0% | 41.1% | 62.6% | 0.0% | 3m 39s |
| 7 | PyMuPDF4LLM (CPU baseline) | **48.9** | 58.5% | 0.0% | 83.9% | 48.3% | 58.7% | 44.4% | 4m 24s |
| — | GROBID | references only | | | | | | 33.3% | 11s |

\* MinerU wrote no per-page output, so its checks are scored against the whole document. Scoring every engine that way gives MinerU 83.0, Granite 82.7, Marker 81.9. Treat the top three as tied on quality and choose by cost.

### Winner per specialty

| Specialty | Winner | Score | Runner-up |
|---|---|---:|---|
| Math | Granite-Docling | 90.8 | MinerU 87.0 |
| Finance (tables) | Granite-Docling | 92.7 | MinerU 90.8 |
| Science (full document) | MinerU 2.5\* | 87.2 | Marker 86.0 |
| Business | Granite-Docling | 89.5 | Marker 87.8 |
| Diagrams | Granite-Docling | 81.1 | Marker 74.9 |
| Pictures / image cheat sheets | MinerU 2.5\* | 68.8 | DeepSeek-OCR 66.3 |
| Degraded synthetic stress set (150 + 96 DPI) | Granite-Docling | 85.8% sim | Marker 84.4% |
| Scholarly references (`science`) | MinerU 2.5 | 86.6% | PaddleOCR 74.5%, GROBID 67.7% |

### Speed and VRAM

| Engine | Warm median s/page | End-to-end s/page† | Cold s/page | Peak VRAM Δ |
|---|---:|---:|---:|---:|
| Docling standard | 0.57 | 0.52 | 2.46 | +10925 MB |
| PyMuPDF4LLM | 0.57 | 0.62 | 0.76 | +7059 MB‡ |
| Marker | 0.66 | 0.77 | 1.64 | not measured‡ |
| PaddleOCR PP-StructureV3 | 1.16 | 1.52 | 4.98 | +29965 MB |
| DeepSeek-OCR | 1.54 | 1.64 | 2.30 | +16844 MB |
| MinerU 2.5 | — (reloads per doc) | 2.90 | 4.18 | +11170 MB |
| Granite-Docling V2 2B | 9.42 | 13.05 | 10.51 | +29455 MB |
| GROBID (6 science docs) | 0.12 | 0.14 | 0.26 | +1 MB |

† `total_wall_sec / total_pages` from `scores.json`, failures included (Granite's figure includes two 900 s timeouts). ‡ The VRAM sampler watches the whole card. PyMuPDF4LLM is CPU-only, so its delta comes from other activity on the card. Marker's +2 MB is the idle band, not a working set.

### Which engine should I use?

- **Best quality and you have the GPU:** Granite-Docling V2 2B, or MinerU 2.5 at about a third of the time and VRAM (confirm MinerU per page first, see caveats).
- **Fast and nearly as good:** Marker. 80.2 overall at 0.66 s/page, and the best unit-check rate.
- **Fastest GPU pipeline, tables but no math:** Docling standard. 0.57 s/page, zero failures, TEDS-lite 82.1%, math 0%.
- **Image-only cheat sheets and infographics:** MinerU 2.5 or DeepSeek-OCR, but nothing scores above 69, so check the output by eye.
- **Bibliographies from papers:** MinerU 2.5 (86.6%). GROBID's counts are as good, but its author-year anchors are worse.
- **Born-digital PDFs on a CPU:** PyMuPDF4LLM. It reads the text layer and returns nothing on scans.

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

Useful flags: `--device cuda|mps|cpu` (default `mps` on Apple Silicon, else `cuda`), `--docs math-01,fin-02` (subset), `--merge` (add or replace one engine in an existing `results.json`), `--judge-from <scores.json>` (rescore without new judge calls), `--check-scope document` (score every engine on the whole document), `--granite-backend auto|mlx|transformers`, `--mineru-per-page` (see below).

Raw Markdown stays in `results/<run-id>/outputs/` and is git-ignored. A published run commits `scores.json` and `SCORESHEET.md`. The registry and the combined report are committed separately (below).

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

- **Granite-Docling** hit the 900 s cap on `pic-03` and `pic-05` (12-page cheat sheets) and crashed twice on `pic-08` (`RuntimeError: Pipeline VlmPipeline failed`). All three score as failed.
- **GROBID** returned an empty TEI body for `sci-05` and HTTP 500 for `sci-06`, twice each. It is scored on 4 of 6 science documents.
- **Marker VRAM** was not captured: +2 MB delta, 2422 MB raw peak, which is the idle band.
- **MinerU** in `p4-full` wrote no per-page output, so its unit checks are document-scoped. That flaw first made it look like a 50.8-point engine with an 8.5% check rate. The root cause and the rescore are in [`docs/RECOMMENDATION.md`](./docs/RECOMMENDATION.md#the-mineru-finding). A page-scoped MinerU number needs one reconversion, which `--mineru-per-page` now provides when the installed CLI supports page ranges.
- **PaddleOCR on RTX 50-series** needs PaddlePaddle's CUDA 12.9 wheel. PyPI `paddlepaddle-gpu` 2.6.2 does not run there. `setup_venvs.ps1` picks the wheel automatically.
- **One machine, one run, a private 45-document corpus.** Expect your documents to rank engines differently. That is the reason to run this harness yourself.

## Documentation

- [docs/RUNNING.md](./docs/RUNNING.md): prerequisites, `setup_venvs.sh`, offline run flow, scoring, combined HTML report
- [docs/METHODOLOGY.md](./docs/METHODOLOGY.md): formulas, weights, fail/empty rules, Total Wall, worked example, audit checklist
- [docs/RECOMMENDATION.md](./docs/RECOMMENDATION.md): what the `p4-full` numbers mean, caveats, reproduce commands
- [docs/CORPUS.md](./docs/CORPUS.md): corpus composition and synthetic stress recipe
- [docs/N8N-WEBHOOK.md](./docs/N8N-WEBHOOK.md): the stable `results.json` / `scores.json` contract
- [SPEC.md](./SPEC.md): architecture and acceptance checks
- [AGENTS.md](./AGENTS.md): guide for maintainers and coding agents

## License

MIT. See [LICENSE](./LICENSE). Engine libraries and model weights keep their own licenses. Check them before you redistribute outputs.
