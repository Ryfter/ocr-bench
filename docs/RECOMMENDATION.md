# Recommendation

Run `p4-full`: one Windows 11 box with an NVIDIA RTX 5090 (32 GB). Eight contenders, 45 documents, 423 pages, conversion offline after the weights were downloaded. Every number below comes from [`results/p4-full/SCORESHEET.md`](../results/p4-full/SCORESHEET.md), which is rendered from `results/p4-full/scores.json`. Weights and formulas are in [`METHODOLOGY.md`](./METHODOLOGY.md).

## Short answer

- **Fast path: keep Docling standard.** It scores 70.7 overall, had zero failures, and runs at 0.57 s/page warm with a +10925 MB peak VRAM delta.
- **Quality path: keep Granite-Docling V2 2B for now, with MinerU 2.5 as the leading candidate to replace it.** Granite leads at **83.5**. MinerU (`vlm-transformers`) is **83.0**. It is about 4.5× faster end to end (2.90 s/page against Granite's 13.05 s/page, both `total_wall_sec / total_pages`; MinerU's figure includes its per-document model reload) and uses +11170 MB peak VRAM against Granite's +29455 MB.
- **Before switching to MinerU:** reconvert once with an adapter that writes per-page output. MinerU's unit checks in this run were scored against the whole document, not page by page (see [the MinerU finding](#the-mineru-finding)).
- **GROBID stays a references-only side path.** MinerU beats it on scholarly references (86.6% vs 67.7%).

## Leaderboard

| Rank | Engine | Overall | Checks | Struct/Math | Fail/Empty | Warm s/page | Peak VRAM Δ |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | Granite-Docling V2 2B | **83.5** | 80.0% | 91.6% | 6.7% | 9.42 | +29455 MB |
| 2 | MinerU 2.5 (`vlm-transformers`) | **83.0** | 82.3%* | 90.8% | 0.0% | — (reloads per doc) | +11170 MB |
| 3 | Marker (Surya) | **80.2** | 84.6% | 63.4% | 0.0% | 0.66 | +2 MB† |
| 4 | DeepSeek-OCR (Ollama) | **76.7** | 83.9% | 49.2% | 0.0% | 1.54 | +16844 MB |
| 5 | PaddleOCR PP-StructureV3 | **70.8** | 63.1% | 84.7% | 0.0% | 1.16 | +29965 MB |
| 6 | Docling standard | **70.7** | 73.9% | 41.1% | 0.0% | 0.57 | +10925 MB |
| 7 | PyMuPDF4LLM (CPU) | **48.9** | 58.5% | 48.3% | 44.4% | 0.57 | +7059 MB |
| — | GROBID | references only | | | 33.3% of 6 | 0.12 | +1 MB |

\* Document-scoped. † Idle band, not a measurement. See caveats.

The top three are close enough that check scoping can reorder them. Scoring **every** engine's checks against the whole document (`--check-scope document`) gives MinerU 83.0, Granite 82.7, Marker 81.9. Read the top of this table as a three-way tie, separated by cost.

## Best per specialty

| Specialty | Winner | Score | Runner-up |
|---|---|---:|---|
| Math | Granite-Docling | 90.8 | MinerU 87.0 |
| Finance | Granite-Docling | 92.7 | MinerU 90.8, Marker 90.3 |
| Science (full document) | MinerU 2.5 | 87.2 | Marker 86.0, Granite 81.0 |
| Business | Granite-Docling | 89.5 | Marker 87.8, DeepSeek-OCR 87.6 |
| Diagrams | Granite-Docling | 81.1 | Marker 74.9 |
| Pictures (image cheat sheets) | MinerU 2.5 | 68.8 | DeepSeek-OCR 66.3, Marker 65.2, Granite 47.8 |
| Degraded synthetic stress set | Granite-Docling | 85.8% sim | Marker 84.4%, MinerU 82.9% |
| Scholarly references | MinerU 2.5 | 86.6% | PaddleOCR 74.5%, GROBID 67.7% |

MinerU's science and pictures wins rest on document-scoped checks. The science margin (1.1 points over Marker) is inside the scoping effect.

## The MinerU finding

The first scoring of this run put MinerU 6th at 50.8, with unit checks at 8.5% (present 11.1%, absent 0%, order 5.7%) while text similarity was 82.0% and synthetic similarity 82.9%. The cause was in the harness, not the engine output.

- **What happened.** Checks are scored per page. Engines hand the scorer page boundaries through a `<doc>.pages.json` file. The MinerU runner reads page text from MinerU's `*_content_list.json`. The MinerU 4.4.4 `mineru-kit` output it got had no file the runner recognized, so the runner wrote no `.pages.json` for any of the 45 documents. MinerU's Markdown has no page delimiters either.
- **Why it collapsed.** With no page text, the scorer gave every check on page 2 or later an empty string. MinerU passed 11 of 18 checks on page 1, about the same as the other engines, and 0 of 112 on every later page: 11/130 = 8.5%. Every `absent` check failed, because the scorer refuses `absent` credit on an empty page.
- **Fix.** When an engine provides no page boundaries, the scorer now scores checks against the whole document and records `check_scope: "document"`. The scoresheet flags it under the leaderboard. The MinerU runner also accepts nested per-page content lists, logs when it finds no page text, and records `page_split` in each document's metadata. Regression tests cover the scorer fallback, the report flag, and the runner parser.
- **Rescore.** `p4-full` was rescored from the stored outputs with no reconversion and no new judge calls (`--judge-from` reused the stored `gemma4:26b` scores). MinerU's checks are now 82.3% (present 87.6%, absent 50.0%, order 74.3%, table cell 80.0%, math 100%) and its overall is 83.0. No other engine's component scores moved. The same fallback, applied once to GROBID, had lifted its unit-check rate from 0.0% to 4.5%: GROBID writes bibliography Markdown with no page split, and `absent` checks then passed because a running header is not in a bibliography. That is not a document score. References-only engines now fail closed on unit checks when they write no page split, which puts GROBID back at 0.0%. Its reference score (67.7%) did not change at either step. Every other engine stays `check_scope: page`. MinerU is `document`.
- **What document scope does.** On the engines that do write page text, switching their checks to document scope moved pass rates by −2.3 to +3.1 points (Granite −2.3, DeepSeek-OCR −1.5, PyMuPDF4LLM −0.8, Marker and PaddleOCR 0, Docling +3.1). Document scope is looser for `present` (text can match on the wrong page) and stricter for `absent` (a running header anywhere fails). That stricter `absent` rule is why MinerU's absent rate is 50% here.
- **What is still open.** A page-scoped MinerU number needs one reconversion with page output. Until then MinerU's 83.0 is an estimate with roughly ±1 overall point of scoping uncertainty.

## Other contenders

**Marker** is the practical choice when Granite's time and VRAM are too high and you want a warm, resident worker. Overall 80.2, warm median 0.66 s/page, zero failures, and checks at 84.6%, the highest of any engine. This run's peak VRAM delta is **+2 MB**, raw peak **2422 MB**. That is the idle band, not a 2 MB model. The sampler did not catch a real Marker working set.

**DeepSeek-OCR** (local Ollama) has the highest judge score (84.8%) and is second on image cheat sheets. Overall 76.7, warm median 1.54 s/page, peak delta +16844 MB. It is weak on tables (TEDS-lite 0%), so do not use it as the default for financial tables.

**PaddleOCR PP-StructureV3** finished 45/45 with no failures (overall 70.8, warm median 1.16 s/page, struct/math 84.7%, judge 50.6%). Peak delta +29965 MB. On a 50-series GPU the PyPI `paddlepaddle-gpu` 2.6.2 package does not run. This run used PaddlePaddle's Windows CUDA 12.9 wheel (`paddlepaddle_gpu` 3.0.0.dev20250717) with `paddleocr` and `paddlex[ocr]` 3.8.0. `scripts/setup_venvs.ps1` now pins that install and selects it automatically on compute capability 12.x.

**Docling standard** is 70.7 overall with zero failures. Its struct/math figure, **41.1%**, is a blend: TEDS-lite 82.1% on tables and math score 0%. It handles tables well and does not emit LaTeX, so it should not be the only engine for math.

**PyMuPDF4LLM** is the text-layer baseline. Overall 48.9, fail/empty 44.4%, synthetic similarity 0%. That is the expected result on image-only pages, not an OCR failure.

**GROBID** is omitted from the general rank and scored only on references. It returned references for 4 of 6 science documents (ref score 67.7%, count recall 94.0%, anchor fidelity 56.5%). Its count recall matches MinerU. Its anchor fidelity does not.

## Synthetic degradation

These are image-only pages at 150 DPI and 96 DPI, with 1.5° skew, noise, and JPEG artifacts. The OCR engines barely move between the two resolutions: the largest drop is PaddleOCR's 1.4 points. Granite has the highest similarity (86.2% at 150 DPI, 85.5% at 96 DPI). PyMuPDF4LLM scores 0% at both, because there is no text layer.

## Caveats

- **Granite-Docling timeouts and crash.** `pic-03` and `pic-05` (12-page image cheat sheets) hit the 900 s per-document cap. A similar sheet, `pic-04`, finished in about 607 s, so these are caps, not hangs. `pic-08` failed twice with `RuntimeError: Pipeline VlmPipeline failed` and was not retried a third time. All three score as failed, empty output.
- **GROBID `sci-05` and `sci-06`.** `sci-05` came back as an empty TEI body (`ParseError: no element found`). `sci-06` returned HTTP 500. Both repeated on a second run.
- **Marker VRAM.** Not measured (see above).
- **MinerU checks are document-scoped,** and MinerU reloads its models for every document, so it has no warm figure. Its 2.90 s/page is end to end, reloads included. The cold figure (4.18 s/page) is the first document only.
- **Granite recovery.** Granite's first eleven documents were recovered after the worker exited before `results.json` was flushed. `math-01` peak VRAM is omitted because another model was still resident. `sci-02` stays marked cold so its reload is not counted as warm.
- **One machine, one run.** No repeat runs, so there are no error bars beyond the scoping sensitivity above.

## Reproduce

Raw outputs are not in git (they contain converted page text). With a copy of the run directory and the corpus:

```bash
# Rescore from stored outputs, reusing the stored judge scores (no reconversion, no judge calls)
ocr-bench score --run results/p4-full --corpus "$OCR_BENCH_CORPUS" \
  --judge-from results/p4-full/scores.json

# Sensitivity run in a copy (score overwrites <run>/scores.json): every engine scored on the whole document
cp -r results/p4-full results/p4-full-docscope
ocr-bench score --run results/p4-full-docscope --corpus "$OCR_BENCH_CORPUS" \
  --judge-from results/p4-full/scores.json --check-scope document

# Regenerate the scoresheet from scores.json alone (works from a clean clone)
ocr-bench report --run results/p4-full --out results/p4-full/SCORESHEET.md
```

`--judge-from` is read before anything is written, so it can point at the `scores.json` being replaced.

## Apple Silicon (M4, 24 GB unified)

Run `apple-m4-24gb` measured **seven** conversion engines (GROBID still blocked: no Java, Docker, or service on :8070 — see [`BLOCKERS.md`](../results/apple-m4-24gb/BLOCKERS.md)). **Granite-Docling V2 2B (MLX)** leads overall on the Mac at **87.5** (22.81 s/p warm, +5499 MB RSS). **Marker (Surya) MPS** is the speed sweet spot at **78.7** and **0.26 s/p**. **MinerU 2.5** leads M4 science at **88.6** specialty / **86.6%** scholarly references. **PyMuPDF4LLM** leads M4 finance at **93.9** and **0.39 s/p** (+2336 MB RSS), but its **71.7** overall is not comparable with **48.9** on `rtx-5090-32gb` without Tesseract: the Mac OCR'd image-only pages. DeepSeek-OCR matches the 5090 on quality (**76.8** vs **76.7**) but runs **8.6×** slower warm (13.28 s/p vs 1.54). **PaddleOCR** on M4 is CPU-bound (**26.63 s/p**, +18608 MB RSS, **4.4%** fail/empty on `pic-06` / `pic-08`). The VLM judge for the M4 run used the 5090 box's Ollama (`judge.endpoint: remote-ollama`, same `gemma4:26b` settings as `p4-full`). Full seven-engine routing table: [`results/apple-m4-24gb/SCORESHEET.md`](../results/apple-m4-24gb/SCORESHEET.md) §8.

## What to add next

1. Reconvert MinerU once with page output and confirm its check score page by page. If it holds, MinerU replaces Granite as the quality default.
2. Re-measure Marker's peak VRAM on an otherwise idle card.
3. Treat image cheat sheets as their own follow-up. The best score is 68.8, and Granite timed out or crashed on three of them.
4. Keep GROBID optional. If reference extraction becomes a requirement, MinerU's 86.6% is the number to beat.
5. Pin PyMuPDF4LLM's `use_ocr` (and document whether Tesseract is present) so its baseline is the same on every machine.
