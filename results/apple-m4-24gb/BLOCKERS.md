# Blockers: `apple-m4-24gb`

These are the engines the Apple M4 bake-off chain marked as blocked or as failed twice, plus environment gaps that still block a full eight-engine comparison. Each scored engine got two tries unless noted. A try is an online warmup on one document, then a timed offline run over all 45. Error lines are quoted exactly from the run logs, with local paths replaced by `<path>`.

## PaddleOCR: missing `paddlex[ocr]` on fresh venv setup (fixed in-repo)

`PP-StructureV3` needs PaddleX OCR extras (`paddlex[ocr]`), which `paddleocr[doc-parser]` pulls in. An earlier `scripts/setup_venvs.sh` installed bare `paddleocr` without those extras. The first timed `paddleocr` attempt then failed silently with 0.0% scores and empty output before the dependency was installed manually. **`scripts/setup_venvs.sh` now installs `paddleocr[doc-parser]`** so new paddle venvs get `paddlex[ocr]` and PP-StructureV3 works out of the box.

The scored M4 run still shows **4.4% fail/empty** on `pic-06` and `pic-08` after the dependency fix — that is engine output, not a missing venv.

## Not run: `grobid`

```
Not run: no Java runtime on this Mac (java -version: 'Unable to locate a Java Runtime'), no Docker, no GROBID service on :8070.
```

GROBID needs a running GROBID service. Install a JDK or Docker, start the service on port 8070, and rerun `--engines grobid`. GROBID is scored only on `science` references, so its absence does not affect the general leaderboard for the seven engines that ran. On `rtx-5090-32gb`, GROBID's reference score is **67.7%** (see [`results/combined/SCORESHEET.md`](../combined/SCORESHEET.md)).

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