# Methodology

How `ocr-bench` turns a folder of engine Markdown into one 0–100 score per engine. Every rule here is implemented in `scoring/metrics.py` (metrics), `scoring/judge.py` (judge), `scoring/report.py` (weights and aggregation), and `ocr_bench.py` (`score` subcommand). If this document and the code disagree, the code is the bug report.

## 1. Standards this borrows from

| Source | What `ocr-bench` takes from it | Link |
|---|---|---|
| **olmOCR-Bench** (Poznanski et al., AllenAI, 2025) | Binary, machine-checkable unit tests per page: text present, text absent (headers and footers), reading order, table cells, math | [arXiv:2502.18443](https://arxiv.org/abs/2502.18443), [allenai/olmocr](https://github.com/allenai/olmocr) |
| **OmniDocBench** (Ouyang et al., CVPR 2025) | Normalized edit distance for text, TEDS for tables, separate math scoring, mixed document types | [arXiv:2412.07626](https://arxiv.org/abs/2412.07626), [opendatalab/OmniDocBench](https://github.com/opendatalab/OmniDocBench) |
| **TEDS** (Zhong et al., PubTabNet, ECCV 2020) | Tree-edit-distance similarity over table trees, with a structure-only variant (TEDS-S) | [arXiv:1911.10683](https://arxiv.org/abs/1911.10683) |
| **CDM** (Wang et al., 2024) | Why raw string distance is wrong for LaTeX (`\frac{1}{2}` vs `1/2`). Motivates canonicalizing LaTeX before comparing | [arXiv:2409.03643](https://arxiv.org/abs/2409.03643) |
| **Nougat** (Blecher et al., 2023) | Edit-distance evaluation of scientific PDF-to-Markdown | [arXiv:2308.13418](https://arxiv.org/abs/2308.13418) |
| **CER / WER** | Levenshtein distance over characters and words, normalized by reference length | standard |

`ocr-bench` is not a reimplementation of any of these. It uses their metric ideas on a private, bring-your-own corpus.

## 2. Inputs per document

For each engine and document, the scorer reads:

- `outputs/<engine>/<slug>.md`, the full Markdown.
- `outputs/<engine>/<slug>.pages.json` (optional), `{"pages": [...]}` with one string per converted page. Engines that can attribute text to pages write it.
- `checks/<slug>.jsonl`, the unit checks (in git, each string at most 200 characters).
- Reference text: the PDF's own text layer for born-digital documents (PyMuPDF `get_text("text")`, respecting `page_range`), or `<slug>.gt.txt` for synthetic documents. Documents with no text layer, or a garbled one (`raw_text_layer_garbled`), get no text-similarity score.

A document is **failed or empty** when the engine exited non-zero, timed out (default 900 s), or produced fewer than 20 non-whitespace characters. Failed documents score 0 on every metric that applies to them.

## 3. Text normalization

`normalize_text` applies Unicode NFKC, expands ligatures (`ﬁ` → `fi`), strips Markdown syntax (image and link targets, heading markers, `*_`~` emphasis), and collapses whitespace. Checks additionally lowercase. All text metrics compare normalized strings.

## 4. Metrics

### 4.1 Text similarity, CER, WER

With Levenshtein character distance $d_c$ and word distance $d_w$ between normalized hypothesis $h$ and reference $r$:

$$\text{NED} = \frac{d_c(h, r)}{\max(|h|, |r|, 1)}, \qquad \text{TextSim} = 1 - \text{NED}$$

$$\text{CER} = \frac{d_c(h, r)}{\max(|r|, 1)}, \qquad \text{WER} = \frac{d_w(h, r)}{\max(|\text{words}(r)|, 1)}$$

NED is bounded in [0, 1], so an engine that hallucinates pages cannot go negative. CER and WER are reported for diagnosis only.

- **`text_sim`** is the mean TextSim over real (born-digital) documents.
- **`synth_sim`** is the mean TextSim over the synthetic image-only documents.

Caveat: on born-digital documents the reference *is* the text layer, so text-layer extractors (PyMuPDF4LLM) score well on `text_sim` by construction. `synth_sim` and the checks are what separate real OCR from copying the text layer.

### 4.2 Unit checks (olmOCR-Bench style)

Each line of `checks/<slug>.jsonl` is one assertion about one page (`"page"` is the 1-indexed page of the original PDF). Born-digital checks are taken from the text layer. Checks on image-only pages were proposed by a local vision model and are tagged `"source": "vlm-proposed"`.

| Type | Passes when |
|---|---|
| `present` | The target text appears in the page's text. Exact substring first. Otherwise targets of 12+ characters may match fuzzily (RapidFuzz `partial_ratio` ≥ 0.85). Shorter targets must match exactly. |
| `absent` | The target (a running header, footer, or watermark) does **not** appear verbatim in the page's text. An empty page or failed document fails, so producing nothing never earns `absent` credit. |
| `order` | Both `before` and `after` match (≥ 0.85) and `before` starts first. |
| `table_cell` | `header_or_row` and `cell` are found in the **same row** of a parsed Markdown or HTML table (or on the same line when the output has no table markup). |
| `math` | Some explicit math span in the page (`$…$`, `$$…$$`, `\(…\)`, `\[…\]`, `equation`/`align`/`gather`/`multline` environments) matches the target LaTeX with token similarity ≥ 0.80 after canonicalization (§4.4). Braces are kept, so `\frac{12}{3}` ≠ `\frac{1}{23}`. |

Rates are **pooled**, not averaged per document:

$$\text{CheckPassRate} = \frac{\sum_{\text{docs}} \text{passed}}{\sum_{\text{docs}} \text{total}}$$

The same pooling gives the per-type rates in the scoresheet.

**Check scope.** A check is scored against the text of its own page. The scorer finds pages in `<slug>.pages.json`, or in explicit delimiters inside the Markdown (`<!-- ocr-bench-page-break -->`, form feed, or a `---` rule between blank lines). When a full-document engine provides neither, its checks are scored against the **whole document**. The document then records `check_scope: "document"`, the leaderboard row records the engine's scope (`page`, `document`, or `mixed`), and the scoresheet prints a note under the leaderboard. Whole-document scope is looser for `present` (the text may match on the wrong page) and stricter for `absent` (a running header anywhere fails the check).

References-only engines are the exception. Their Markdown is a bibliography extract, not the document, so a missing page split does not fall through to whole-document scoring. Those checks are scored against empty pages and fail closed, including `absent`. `--check-scope document` still overrides that and scores the extract.

**MinerU per-page mode.** MinerU's whole-document CLI output does not always carry a page split (it did not in `p4-full`). `ocr-bench run --mineru-per-page` calls the `mineru` CLI once per page with `--start i --end i` (0-indexed) and writes each page's Markdown to `<slug>.pages.json`, so per-page checks apply. The runner first checks that `mineru --help` lists `--start` and `--end`. If the installed CLI lacks them, or the venv has the MinerU 4 `mineru-kit` CLI (page-range syntax not verified for this harness), it converts the whole document as before and records `metadata.per_page: false` with a `per_page_reason`. Each page reloads MinerU's models, so per-page wall time is much higher and is **not** comparable with a whole-document MinerU run. Use it for check scope, not for speed.

`ocr-bench score --check-scope document` scores **every** engine against the whole document. That gives a like-for-like comparison when one engine cannot be scored per page. In `p4-full`, it moved the per-page engines' check rates by −2.3 to +3.1 points (Granite −2.3, DeepSeek-OCR −1.5, PyMuPDF4LLM −0.8, Marker and PaddleOCR 0, Docling +3.1).

### 4.3 TEDS-lite (tables)

Applies only to documents with ground-truth tables (`"type": "table"` checks carrying `gt_table`). Predicted tables are parsed from Markdown pipe tables and HTML (`rowspan`/`colspan` kept). Each table is a two-level tree, table → rows → cells. Rows are aligned by dynamic-programming edit distance: inserting or deleting a row costs 1 plus its cell count, and substituting one row for another costs the cell-level edit distance between them. Cell substitution uses normalized cell-text distance plus span mismatches.

$$\text{TEDS-lite}(T_p, T_g) = 1 - \frac{\text{cost}(T_p, T_g)}{\max(|T_p|, |T_g|, 1)}, \qquad |T| = 1 + \text{rows} + \text{cells}$$

When a page has several tables, ground-truth tables are matched one-to-one to predicted tables to maximize total similarity. An unmatched ground-truth table scores 0. A failed document, or one with no predicted table, scores 0. The structure-only variant (`teds_s`, cell text ignored) is stored for diagnosis. This is a simplified TEDS. It is not the PubTabNet reference implementation.

### 4.4 Math score

LaTeX is canonicalized before comparison: `\left`/`\right` and `\big` sizing are removed, `\mathrm{}`/`\text{}`/`\mathbf{}`-style wrappers are unwrapped, `\cdot` and `\times` become `*`, `\le`/`\ge` become `≤`/`≥`, and spacing is normalized. `math_score` is the mean best token similarity over a document's `math` checks (0 on failed documents). It needs no TeX installation and is deterministic, so it is an approximation of CDM, not CDM.

### 4.5 Struct/math

$$\text{struct\_math} = \text{mean}(\text{teds\_lite}, \text{math\_score})$$

over whichever of the two exist for the engine. An engine with perfect tables and no LaTeX output therefore scores 50%. Docling standard in `p4-full` is the example: TEDS-lite 82.1%, math 0%, struct/math 41.1%.

### 4.6 Scholarly references (`science` documents only)

The reference bibliography comes from the PDF text layer's References section. Each reference is reduced to an anchor: its first word of three or more letters (usually the first author's surname) and its first year. Duplicate anchors are merged. In the prediction, entries are taken only from inside a `References`/`Bibliography`/`Works cited` heading.

$$\text{CountRecall} = \min\!\left(1, \frac{\hat N}{N}\right), \qquad \text{AnchorFidelity} = \frac{\#\text{anchors found inside one predicted entry (1-to-1)}}{\#\text{anchors}}$$

$$\text{RefScore} = 0.3 \cdot \text{CountRecall} + 0.7 \cdot \text{AnchorFidelity}$$

When the prediction has no reference section, `ref_score` is null. GROBID is ranked only on this metric, because it extracts bibliographic structure rather than full-page layout.

### 4.7 Local VLM judge

The judge is Ollama `gemma4:26b` in vision mode at `temperature: 0`, `seed: 42`, with the prompt in [`prompts/vlm_judge.txt`](../prompts/vlm_judge.txt). Synthetic documents are not judged.

- **Pages judged:** every page that has a check, rendered from the same page-range slice the engine converted. When a document has no checks, page 1 is judged.
- **Input:** the page image plus that page's Markdown (or the whole Markdown when the engine wrote no page text). The prompt tells the judge not to penalize text from neighboring pages.
- **Rubric:** integers 1–5 on `reading_order`, `tables`, `equations`, `captions`, `cheatsheet_fidelity`. `tables`, `equations`, and `captions` may be `null` when the page has none, and null dimensions are left out of the mean.
- **Normalization:** page norm $= (\overline{s} - 1)/4$. Document norm is the mean of its page norms. The engine's `vlm_judge_norm` is the mean over its judged documents.
- **Zero rules:** empty or failed output scores 0 without calling the model. A judge HTTP or parse error also scores 0 and sets `judge_failed`. That keeps the judge weight shared across engines, so a broken judge cannot drop the weight and lift an engine.
- **Privacy:** the judge's free-text rationale is discarded, so no page quotes reach `scores.json`.
- **Reuse:** `--judge-from <scores.json>` reuses stored judge results by (engine, document) and makes no new judge calls for those documents.

### 4.8 Reliability, speed, memory

- **Reliability** $= 1 - \text{fail\_empty\_rate}$ over attempted documents.
- **Latency** is wall seconds per converted page. The first document in a persistent worker is **cold** (it includes model load). Later documents in the same live worker are **warm**, reported as median and mean. Engines that reload per document (MinerU's CLI) have no warm figure, rather than a cold reload labeled as warm.
- **Peak VRAM delta:** one idle baseline is sampled before an engine starts, then `nvidia-smi --query-gpu=memory.used` is polled every 250 ms. Delta $= \max(0, \text{peak} - \text{baseline})$. Raw peak is also stored. The sampler sees the whole card, so other resident models inflate raw peak, and a short-lived working set can be missed entirely (Marker in `p4-full`).

- **Memory field (`peak_mem_delta_mb`, `mem_kind`).** Every doc and engine summary also carries a device-neutral memory figure. On a machine with `nvidia-smi` it equals the VRAM delta above and `mem_kind` is `cuda-vram`. On macOS it is `unified-rss` (next bullet). Elsewhere both are null.
- **Unified memory (Apple Silicon, `mem_kind: unified-rss`).** There is no `nvidia-smi`, and the GPU shares system RAM. `ps -A -o pid=,ppid=,rss=,comm=` is polled every 250 ms (standard library only), and the RSS of the runner process plus all of its descendants is summed. The runner tree does not exist before the engine starts, so its baseline is 0. A persistent worker's later documents therefore include the model weights it already holds, the same as the VRAM delta. For the Ollama engine (`deepseek-ocr`), the processes named `ollama` (server, menu-bar app, and model-runner children) are added, and their RSS sampled once before the engine starts is subtracted. A one-shot runner that exits before the first sample records null.
- **Unified RSS is not comparable 1:1 with a CUDA VRAM delta.** It measures a different quantity:
  - It **overcounts** relative to VRAM: RSS includes everything resident in the process (interpreter, libraries, rendered page images, CPU-side tensors), not only accelerator allocations.
  - It can **undercount** accelerator memory: Metal buffers held by the GPU driver (MPS, MLX) are not always attributed to process RSS, and macOS compresses idle pages, which leaves RSS. Under memory pressure (other apps sharing the same RAM) RSS falls.
  - Compare `unified-rss` numbers only with other `unified-rss` numbers from the same Mac, ideally with nothing else heavy running. The scoresheet marks these cells `(RSS)` and heads the column `Peak Mem Δ`.
- **Device.** Each engine records `device_requested` (`--device`) and `device`, the device it actually ran on as reported by the runner. PaddleOCR has no Metal build, so `--device mps` runs it on CPU, with a note. DeepSeek-OCR records `ollama-managed` because the Ollama server chooses its own accelerator. Granite-Docling's backend (`docling-vlm-mlx:<repo>` or `docling-vlm:<repo>`) is recorded in `backend`.

Speed and memory are **not** part of the quality score. They sit beside it so you can pick quality per second or per GB for your hardware.

## 5. Overall score

$$\text{Overall} = 100 \times \frac{\sum_{k \in A} w_k\, m_k}{\sum_{k \in A} w_k}$$

$A$ is the set of components that exist for the engine. A missing component (no judge run, no tables in the subset) drops out, and the remaining weights are renormalized. `scores.json` records the active, renormalized weights per engine.

| Component $m_k$ | Weight $w_k$ |
|---|---:|
| `check_pass_rate` | 0.35 |
| `synth_sim` | 0.20 |
| `text_sim` | 0.15 |
| `struct_math` | 0.15 |
| `vlm_judge_norm` | 0.10 |
| `reliability` | 0.05 |

Engines with no attempted documents get a null score and are left out of the ranking. References-only engines (GROBID) get a null overall score and appear in the references table.

### Specialty scores

A specialty score uses the same renormalized formula, restricted to that specialty's documents (real and synthetic). `struct_math` is split into `teds_lite` 0.075 and `math_score` 0.075, then these overrides apply:

| Specialty | Override |
|---|---|
| `math` | `math_score` → 0.30 |
| `finance` | `teds_lite` → 0.30 |
| `science` | adds `ref_score` at 0.20 |
| `diagrams`, `pictures` | `check_pass_rate` → 0.45, `vlm_judge_norm` → 0.25 |
| `business` | none |

The override vectors sum to more than 1. Renormalization divides by the sum, which preserves their ratios. Specialty reliability is the share of that specialty's documents that did not fail.

### Scoring and weighting flow

```mermaid
flowchart TD
  subgraph inputs [Per engine outputs]
    MD[Markdown + optional pages.json]
    CHK[checks/slug.jsonl]
    REF[PDF text layer or gt.txt]
  end
  subgraph metrics [Deterministic metrics per document]
    NORM[normalize_text]
    CHK --> UNIT[Unit checks pooled]
    REF --> NORM
    MD --> NORM
    NORM --> TEXT[text_sim / synth_sim]
    NORM --> TEDS[TEDS-lite on table checks]
    NORM --> MATH[math_score on math checks]
    MD --> REFS[ref_score on science docs]
  end
  subgraph judge [Optional VLM judge]
    IMG[Page raster] --> VLM[Ollama gemma4:26b temp=0 seed=42]
    MD --> VLM
    VLM --> JNORM[vlm_judge_norm]
  end
  subgraph rollups [Engine rollups]
    UNIT --> CPR[check_pass_rate]
    TEXT --> TSYN[synth_sim + text_sim]
    TEDS --> SM[struct_math = mean teds_lite math_score]
    MATH --> SM
    FAIL[fail_empty_rate] --> REL[reliability = 1 - fail_empty]
  end
  subgraph score [0-100 composite]
    CPR --> W[Weighted sum with renormalization]
    TSYN --> W
    SM --> W
    JNORM --> W
    REL --> W
    W --> OVR[overall_score]
  end
  subgraph side [Not in quality score]
    MD --> WALL[total_wall_sec sum of doc wall times]
    MD --> MEM[peak VRAM delta or unified RSS]
  end
```

### When a component is missing

Renormalization is automatic: only components with a non-`null` engine-level value enter $A$. Examples:

| Situation | Dropped component | Effect |
|---|---|---|
| `ocr-bench score` without `--judge` | `vlm_judge_norm` | Remaining five weights are divided by 0.90 instead of 1.00 |
| Engine has no LaTeX and no table GT | `struct_math` (both `teds_lite` and `math_score` null at rollup) | The 0.15 struct/math bucket is omitted |
| References-only engine (GROBID) | Entire overall composite | Overall is `null`; only `ref_score` tables apply |
| Synthetic-only corpus slice | `text_sim` (no born-digital docs) | Born-digital text weight drops out of the average |

`scores.json` → `leaderboard[].active_weights` stores the **renormalized** weights actually used for that engine's overall line.

## 6. Fail/empty, reliability, and Total Wall

A document is **failed or empty** (§2) when:

- the engine subprocess exits non-zero,
- the run hits the per-document timeout (default **900 s**), or
- the Markdown has **fewer than 20 non-whitespace characters** after normalization.

For such a document, every applicable metric is forced to **0** (checks, text similarity, TEDS-lite, math, judge). Skipped documents (engine does not support the doc type) are omitted from denominators.

**Reliability** at engine level:

$$\text{reliability} = 1 - \text{fail\_empty\_rate}, \qquad \text{fail\_empty\_rate} = \frac{\#\text{failed or empty attempted docs}}{\#\text{attempted docs}}$$

**`total_wall_sec`** is the **sum of per-document wall seconds** for all attempted documents, including failures and timeouts. A timed-out document contributes up to the timeout cap to the sum. It is **not** divided by pages in the score; scoresheets print a human label via `format_total_wall_sec` (for example `1m 46s`, `11m 47s`, `2h 42m`). Warm/cold **seconds per page** are separate latency statistics on successful timing samples; MinerU-style per-document reloads may leave warm median empty while `total_wall_sec` still reflects full end-to-end time.

Judge wall time is **never** included in `total_wall_sec`.

## 7. Worked example (illustrative)

> **Label:** this walk-through is a pedagogical composite. Numbers are rounded; it is not copied from a single `scores.json` row.

**Document:** born-digital `finance-02`, 3 pages, not synthetic.

1. **Conversion** produces Markdown with a pipe table and no displayed equations.
2. **Normalization** strips headings and collapses whitespace on both hypothesis and reference text layer.
3. **Unit checks** (3 pages × several checks): pooled **8/10** passed → `check_pass_rate = 0.80` for this doc.
4. **Text similarity:** NED **0.12** → `text_sim = 0.88`.
5. **TEDS-lite:** one GT table, predicted table tree edit cost yields **0.76**.
6. **Math:** no `math` checks with scores → `math_score` null for this doc.
7. **VLM judge** (with `--judge`): page norms **(0.75, 0.50, 0.625)** → document `vlm_judge_norm = 0.625`.
8. **Document failed?** No → reliability contribution 1.0.

Engine rollups average/similarity-pool across all real docs; suppose for this engine across the full corpus:

| Component | Engine value $m_k$ |
|---|---:|
| `check_pass_rate` | 0.80 |
| `synth_sim` | 0.85 |
| `text_sim` | 0.88 |
| `struct_math` | 0.76 (only TEDS; math half absent at rollup) |
| `vlm_judge_norm` | 0.62 |
| `reliability` | 0.95 |

Active weights (all six present): sum $w = 1.00$.

$$\text{Overall} = 100 \times (0.35×0.80 + 0.20×0.85 + 0.15×0.88 + 0.15×0.76 + 0.10×0.62 + 0.05×0.95) \approx 80.0$$

If `--judge` had not been run, `vlm_judge_norm` would drop out and the divisor becomes **0.90**, reweighting the five remaining components proportionally.

## 8. Audit checklist

| Question | Where to verify |
|---|---|
| Exact check matching rules | `scoring/metrics.py` (`score_checks`, `normalize_text`) |
| TEDS-lite tree DP | `scoring/metrics.py` (`teds_lite`) |
| LaTeX canonicalization | `scoring/metrics.py` (`canonicalize_latex`) |
| Composite weights / specialty overrides | `scoring/report.py` (`BASE_WEIGHTS`, `_specialty_weights`) |
| Judge prompt and parsing | `prompts/vlm_judge.txt`, `scoring/judge.py` |
| Fail/empty threshold | `scoring/metrics.py` (`failed_or_empty`) |
| `total_wall_sec` aggregation | `engines/base.py` (`EngineRunResult.total_wall_sec`) |
| Markdown scoresheet columns | `scoring/report.py` (`render_markdown_report`) |

## 9. Reproduce

```bash
pip install -e ".[dev]"
pytest -q                                              # metric unit tests, no GPU needed

ocr-bench run --corpus "$OCR_BENCH_CORPUS" --engines docling,marker --run-id my-run
ocr-bench score --run results/my-run --corpus "$OCR_BENCH_CORPUS" --judge    # --judge needs local Ollama
ocr-bench report --run results/my-run --out results/my-run/SCORESHEET.md

# Rescore stored outputs without new judge calls, and the whole-document sensitivity run
ocr-bench score --run results/my-run --corpus "$OCR_BENCH_CORPUS" --judge-from results/my-run/scores.json
ocr-bench score --run results/my-run --corpus "$OCR_BENCH_CORPUS" --judge-from results/my-run/scores.json --check-scope document
```

`report` reads only `scores.json`, so `results/p4-full/SCORESHEET.md` can be regenerated from a clean clone. Step-by-step setup and run instructions for a fresh machine are in [`docs/RUNNING.md`](./RUNNING.md).
