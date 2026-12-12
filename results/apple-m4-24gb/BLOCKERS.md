# Blockers: `apple-m4-24gb`

These are the engines the Apple M4 bake-off chain marked as blocked or as failed twice. Each engine got two tries. A try is an online warmup on one document, then a timed offline run over all 45. Error lines are quoted exactly from the run logs, with local paths replaced by `<path>`.

## Not installed (5 engines)

The chain ran `scripts/setup_venvs.sh` without `--engines`. The script's documented default is `core,pymupdf4llm`, so only those two venvs were built (`setup core: ok`, `setup pymupdf4llm: ok`, exit 0). Each engine below failed the same way on both tries, before converting anything. These were not engine failures on Apple Silicon. The engines have not been tried on the M4.

| Engine | Exact error (both tries) |
|---|---|
| `docling` | `[Docling Standard] unavailable: venv 'docling' not found under venvs dir` |
| `granite-docling` | `[Granite-Docling V2 2B] unavailable: venv 'docling' not found under venvs dir` |
| `marker` | `[Marker (Surya)] unavailable: venv 'marker' not found under venvs dir` |
| `mineru` | `[MinerU 2.5] unavailable: venv 'mineru' not found under venvs dir` |
| `paddleocr` | `[PaddleOCR PP-StructureV3] unavailable: venv 'paddleocr' not found under venvs dir` |

Each try then wrote `Wrote run results -> <path>/results.json` with the engine recorded as `not_run` and 0 documents attempted.

**Unblock:**

```bash
bash scripts/setup_venvs.sh --engines docling,marker,mineru,paddleocr
```

Then warm each cache once with `--online` and rerun the bake-off. Granite-Docling shares the `docling` venv. On Apple Silicon, setup also installs `mlx-vlm` there (`--granite-backend auto` picks MLX).

## Not run: `grobid`

```
Not run: no Java runtime on this Mac (java -version: 'Unable to locate a Java Runtime'), no Docker, no GROBID service on :8070.
```

GROBID needs a running GROBID service. Install a JDK or Docker, start the service on port 8070, and rerun `--engines grobid`. GROBID is scored only on `science` references, so its absence does not affect the general leaderboard.

## False positives: `pymupdf4llm` and `deepseek-ocr`

The chain also marked these two as blocked (`rc=0 check=noengine`, twice each). **They did not fail.** Both completed 45/45 documents on both tries, with 0% failed or empty output. They are scored in [`SCORESHEET.md`](./SCORESHEET.md). These are the last lines of each second try:

```
pymupdf4llm:
  [45/45] synth-diag-96dpi (4p, warm)...
    -> OK 2.16s (0.54s/p, 3807 chars, RSS +766MB)
Wrote run results -> <path>/results.json

deepseek-ocr:
  [45/45] synth-diag-96dpi (4p, warm)...
    -> OK 82.57s (20.64s/p, 11026 chars, RSS +368MB)
Wrote run results -> <path>/results.json
```

The chain's completion check looked for an engine object carrying an `engine` or `name` key next to a top-level `fail_empty_rate`. `results.json` uses `engine_id` and keeps `fail_empty_rate` inside `summary`, so the check found nothing for every engine. The check lives in the external chain, not in this repo. Because of it, the "same error twice" rule ran each of these engines a second time, which added about 1 h 40 min for DeepSeek-OCR.
