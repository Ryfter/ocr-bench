# Corpus Design & Composition (`ocr-bench-v1`)

The benchmark corpus is curated from locally available PDFs (strictly excluding personal, medical, tax, or student-identifying documents) and stored outside git under a configurable corpus root (`OCR_BENCH_CORPUS`). Only anonymous slugs (`<specialty>-<nn>`), structural metadata, SHA-256 digests (`corpus-manifest.json`), and short (`<= 150` char) unit-test assertions (`checks/<slug>.jsonl`) live in git.

## 1. Real-Document Corpus Summary

- **Real PDFs:** 35 documents (`383` effective pages after `page_range` trims on long reports/papers)
- **Synthetic stress set:** 10 paired image-only PDFs (`40` pages = `20` born-digital pages rasterized at both 150 DPI and 96 DPI)
- **Grand total:** 45 benchmark documents (`423` effective pages, well within the 600-page cap)
- **Unit-test checks:** 147 olmOCR-Bench-style assertions (`103` `text-layer`, `44` `vlm-proposed` via local `gemma4:26b` vision); maximum snippet length is `150` characters.

| Specialty | Docs | Effective Pages | Image-Only / Garbled | Representative Content |
|---|---:|---:|---:|---|
| `math` | 5 | 57 | 0 | Equation-dense ML/theory papers, theorems, statistical lab |
| `finance` | 5 | 68 | 0 | Public board budget/consent tables, investor market decks, pricing/economics reports |
| `science` | 6 | 83 | 1 | arXiv preprints, 2-column empirical papers with regression tables & references, 1 image-only academic scan (`sci-06`) |
| `business` | 5 | 69 | 1 | Consulting reports, executive annual reports, 1 garbled custom-font CID report (`biz-05`) |
| `diagrams` | 5 | 33 | 2 | Architecture flowcharts, system diagrams, structured taxonomy matrix, 2 pure-image infographics (`diag-01`, `diag-02`) |
| `pictures` | 9 | 73 | 7 | Image-based visual cheat sheets, field manuals, visual carousels, and scanned reference cards |
| **Total (real)** | **35** | **383** | **11** | |

### Thin Specialties & Explicit Gaps

- **`finance`:** While the corpus includes public institutional budget/consent tables (`fin-01`), market/investor decks (`fin-03`, `fin-04`), and numeric pricing/cost economics studies (`fin-02`, `fin-05`), it **lacks audited corporate SEC 10-K financial statements** (balance sheets / cash-flow statements). Personal tax filings in the source folder were intentionally excluded for privacy. Future corpus additions should include 2–3 public SEC 10-K filings (e.g., EDGAR PDFs).
- **`math` (handwritten / old scanned math):** All 5 `math` docs are born-digital PDFs with embedded LaTeX fonts; optical recognition of mathematical notation is tested indirectly through the `synth-math-150dpi` and `synth-math-96dpi` synthetic stress PDFs. Adding 1–2 scanned vintage math/physics papers would further stress math OCR.
- **`pictures` (strength):** Deliberately over-represented (`9` docs, `7` pure image-only cheat sheets/field guides) to stress dense visual boxes, callouts, and non-linear cheat-sheet layouts.
- **Custom-font CID mojibake (`biz-05`):** Included intentionally — it reports a text layer at the PDF object level, but its font ToUnicode map emits mojibake symbols, forcing genuine OCR engines to outperform text-layer copyists.

## 2. Specialty assignment

Specialties were assigned from each document's content. A closed-answer check on short anonymized opening snippets (at most 320 characters) assigned a specialty when its confidence was at least 0.80. Unsure documents went to a local vision model.
- **27 / 35 docs** were assigned directly (confidence at least 0.80).
- **8 / 35 docs** were unsure (`fin-03`, `fin-04`, `fin-05`, `sci-06`, `diag-01`, `diag-02`, `diag-05`, `pic-07` — primarily image-only PDFs with no opening text snippet, and market/business boundary reports). All 8 were read by local Ollama `gemma4:26b` on page 1 before the specialty was fixed.

## 3. Synthetic Stress Set Recipe

To separate true optical character recognition from embedded PDF text-layer extraction, **20 clean born-digital pages** (4 pages each from `math`, `finance`, `science`, `business`, and `diagrams`/visual-with-text) were deterministically perturbed (`numpy.random.default_rng(42)`) and bundled into **10 paired image-only PDFs**:

| Variant | Slugs | Resolution | Skew | Gaussian Noise ($\sigma$) | JPEG Quality | Ground Truth |
|---|---|---:|---:|---:|---:|---|
| Medium degradation | `synth-*-150dpi` (5 PDFs, 20p) | 150 DPI | +1.5° | 5.0 | 80 | Original PyMuPDF text layer (`.gt.txt`, out of git) |
| Heavy degradation | `synth-*-96dpi` (5 PDFs, 20p) | 96 DPI | +1.5° | 9.0 | 68 | Original PyMuPDF text layer (`.gt.txt`, out of git) |

Every synthetic PDF has **zero text layer** (`has_text_layer: false`, `image_ratio: 1.0`), ensuring pure text-layer baselines score ~0% while real OCR engines can be directly compared across the 150 DPI → 96 DPI degradation cliff.
