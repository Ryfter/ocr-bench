# ocr-bench Report — `p4-full`

- **Timestamp (UTC):** 2026-12-11T18:23:28.426100+00:00
- **Hardware:** NVIDIA GeForce RTX 5090 (32607 MiB)
- **Offline conversion mode:** `True` (`HF_DATASETS_OFFLINE=1`, `HF_HUB_OFFLINE=1`, `MINERU_MODEL_SOURCE=local`, `OCR_BENCH_OFFLINE=1`, `PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True`, `TRANSFORMERS_OFFLINE=1`)
- **Methodology:** See `docs/METHODOLOGY.md` (weights renormalized automatically over active metrics).
- **Regenerate:** `ocr-bench report --run results/p4-full --out results/p4-full/SCORESHEET.md` (reads only `scores.json`).

## 1. Overall Weighted Leaderboard

| Rank | Engine | Overall (0–100) | Checks% | Synth OCR% | Text Sim% | Struct/Math% | VLM Judge% | Fail/Empty% | Warm s/p | Total Wall | Peak VRAM Δ |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **Granite-Docling V2 2B** (`granite-docling`) | **83.5** | 80.0% | 85.8% | 81.1% | 91.6% | 77.6% | 6.7% | 9.42s | 1h 31m | +29455 MB |
| 2 | **MinerU 2.5** (`mineru`) | **83.0** | 82.3% | 82.9% | 82.0% | 90.8% | 67.3% | 0.0% | — | 20m 25s | +11170 MB |
| 3 | **Marker (Surya)** (`marker`) | **80.2** | 84.6% | 84.4% | 81.0% | 63.4% | 70.4% | 0.0% | 0.66s | 5m 24s | +2 MB |
| 4 | **DeepSeek-OCR (Ollama)** (`deepseek-ocr`) | **76.7** | 83.9% | 76.6% | 74.6% | 49.2% | 84.8% | 0.0% | 1.54s | 11m 34s | +16844 MB |
| 5 | **PaddleOCR PP-StructureV3** (`paddleocr`) | **70.8** | 63.1% | 74.9% | 73.4% | 84.7% | 50.6% | 0.0% | 1.16s | 10m 44s | +29965 MB |
| 6 | **Docling Standard** (`docling`) | **70.7** | 73.9% | 77.2% | 80.0% | 41.1% | 62.6% | 0.0% | 0.57s | 3m 39s | +10925 MB |
| 7 | **PyMuPDF4LLM (CPU baseline)** (`pymupdf4llm`) | **48.9** | 58.5% | 0.0% | 83.9% | 48.3% | 58.7% | 44.4% | 0.57s | 4m 24s | +7059 MB |
| ref-only | **GROBID (Science Refs)** (`grobid`) | **ref-only** | 0.0% | — | 6.6% | 0.0% | 4.2% | 33.3% | 0.12s | 11s | +1 MB |

> **Check scope:** `mineru` wrote no per-page output, so its unit checks were scored against the whole document. Every other engine is scored per page. See `docs/METHODOLOGY.md`.

## 2. Per-Specialty Winner Matrix

`pictures` is the image cheat-sheet set (visual cheat sheets, field cards, and other image-only layouts). GROBID is omitted here and scored only under scholarly references.

| Specialty | Winner | `granite-docling` | `mineru` | `marker` | `deepseek-ocr` | `paddleocr` | `docling` | `pymupdf4llm` |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `math` | **granite-docling** (90.8) | 90.8 | 87.0 | 70.9 | 83.5 | 74.7 | 60.5 | 50.7 |
| `finance` | **granite-docling** (92.7) | 92.7 | 90.8 | 90.3 | 67.8 | 72.5 | 80.8 | 76.5 |
| `science` | **mineru** (87.2) | 81.0 | 87.2 | 86.0 | 78.6 | 79.5 | 77.6 | 64.3 |
| `business` | **granite-docling** (89.5) | 89.5 | 84.1 | 87.8 | 87.6 | 70.3 | 77.2 | 51.1 |
| `diagrams` | **granite-docling** (81.1) | 81.1 | 67.4 | 74.9 | 66.3 | 48.1 | 58.7 | 47.4 |
| `pictures` | **mineru** (68.8) | 47.8 | 68.8 | 65.2 | 66.3 | 58.7 | 62.3 | 19.8 |

## 3. Speed & Peak VRAM

| Engine | Backend | Docs | Pages | Total Wall | Cold Wall | Cold s/p | Warm Med s/p | Warm Mean s/p | Peak VRAM Δ | Peak Raw VRAM |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Granite-Docling V2 2B | `docling-vlm:ibm-granite/granite-docling-v2-2b` | 45 | 423 | 1h 31m | 157.65s | 10.51s | 9.42s | 12.27s | +29455 MB | 31987 MB |
| MinerU 2.5 | `mineru-vlm-transformers` | 45 | 423 | 20m 25s | 62.72s | 4.18s | — | — | +11170 MB | 12969 MB |
| Marker (Surya) | `marker-surya-cuda` | 45 | 423 | 5m 24s | 24.63s | 1.64s | 0.66s | 0.73s | +2 MB | 2422 MB |
| DeepSeek-OCR (Ollama) | `ollama:deepseek-ocr:latest` | 45 | 423 | 11m 34s | 34.54s | 2.30s | 1.54s | 1.83s | +16844 MB | 19241 MB |
| PaddleOCR PP-StructureV3 | `paddleocr-ppstructurev3-cuda` | 45 | 423 | 10m 44s | 74.67s | 4.98s | 1.16s | 1.61s | +29965 MB | 31787 MB |
| Docling Standard | `docling-standard-cuda` | 45 | 423 | 3m 39s | 36.89s | 2.46s | 0.57s | 0.64s | +10925 MB | 13391 MB |
| PyMuPDF4LLM (CPU baseline) | `pymupdf4llm-cpu` | 45 | 423 | 4m 24s | 11.47s | 0.76s | 0.57s | 0.54s | +7059 MB | 9526 MB |
| GROBID (Science Refs) | `grobid-references-only` | 6 | 83 | 11s | 3.10s | 0.26s | 0.12s | 0.12s | +1 MB | 8841 MB |

## 4. Synthetic Stress Set (Image-Only, 1.5° Skew + Noise/JPEG)

| Engine | 150 DPI Sim% | 150 DPI CER% | 96 DPI Sim% | 96 DPI CER% | Degradation Δ (96−150) |
|---|---:|---:|---:|---:|---:|
| PyMuPDF4LLM (CPU baseline) | 0.0% | 100.0% | 0.0% | 100.0% | +0.0 pts |
| Docling Standard | 77.3% | 23.0% | 77.0% | 23.3% | -0.3 pts |
| Marker (Surya) | 84.5% | 16.5% | 84.2% | 16.9% | -0.3 pts |
| DeepSeek-OCR (Ollama) | 76.4% | 27.7% | 76.9% | 30.0% | +0.5 pts |
| Granite-Docling V2 2B | 86.2% | 14.2% | 85.5% | 15.0% | -0.7 pts |
| MinerU 2.5 | 83.2% | 17.6% | 82.7% | 18.1% | -0.6 pts |
| PaddleOCR PP-StructureV3 | 75.6% | 24.8% | 74.2% | 26.1% | -1.4 pts |

## 5. Scholarly Reference Extraction (`science` docs)

| Engine | Scope | Docs | Ref Score% | Count Recall% | Anchor Fidelity% |
|---|---|---:|---:|---:|---:|
| MinerU 2.5 | full-doc | 4 | 86.6% | 94.0% | 83.3% |
| PaddleOCR PP-StructureV3 | full-doc | 4 | 74.5% | 70.7% | 76.1% |
| GROBID (Science Refs) | references-only | 4 | 67.7% | 94.0% | 56.5% |
| Marker (Surya) | full-doc | 4 | 52.6% | 52.6% | 52.5% |
| Docling Standard | full-doc | 4 | 47.0% | 51.9% | 44.9% |
| DeepSeek-OCR (Ollama) | full-doc | 4 | 46.9% | 58.1% | 42.1% |
| Granite-Docling V2 2B | full-doc | 4 | 42.0% | 53.3% | 37.2% |

## 6. Unit-Test Check Pass Rate by Type (olmOCR-Bench Style)

| Engine | Overall Checks% | Present% | Absent% | Order% | Table Cell% | Math% |
|---|---:|---:|---:|---:|---:|---:|
| Granite-Docling V2 2B | 80.0% | 80.2% | 100.0% | 77.1% | 60.0% | 100.0% |
| MinerU 2.5 | 82.3% | 87.6% | 50.0% | 74.3% | 80.0% | 100.0% |
| Marker (Surya) | 84.6% | 88.9% | 100.0% | 77.1% | 80.0% | 33.3% |
| DeepSeek-OCR (Ollama) | 83.9% | 85.2% | 100.0% | 74.3% | 100.0% | 100.0% |
| PaddleOCR PP-StructureV3 | 63.1% | 66.7% | 100.0% | 40.0% | 100.0% | 100.0% |
| Docling Standard | 73.9% | 77.8% | 100.0% | 62.9% | 100.0% | 0.0% |
| PyMuPDF4LLM (CPU baseline) | 58.5% | 58.0% | 16.7% | 65.7% | 100.0% | 0.0% |

## 7. Per-Document Diagnostic Breakdown

| Engine | Doc | Specialty | Status | Text Sim% | Checks% | TEDS-lite% | Math% | Ref% | VLM Judge% |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `granite-docling` | `math-01` | `math` | ok | 87.5% | 100.0% (4/4) | — | 100.0% | — | 93.8% |
| `granite-docling` | `math-02` | `math` | ok | 88.4% | 100.0% (5/5) | — | 96.9% | — | 94.4% |
| `granite-docling` | `math-03` | `math` | ok | 92.6% | 33.3% (1/3) | — | — | — | 50.0% |
| `granite-docling` | `math-04` | `math` | ok | 85.6% | 100.0% (3/3) | — | — | — | 100.0% |
| `granite-docling` | `math-05` | `math` | ok | 68.2% | 100.0% (4/4) | 100.0% | — | — | 100.0% |
| `granite-docling` | `fin-01` | `finance` | ok | 96.7% | 100.0% (3/3) | — | — | — | 50.0% |
| `granite-docling` | `fin-02` | `finance` | ok | 90.6% | 100.0% (4/4) | 73.0% | — | — | 87.5% |
| `granite-docling` | `fin-03` | `finance` | ok | 69.1% | 100.0% (3/3) | — | — | — | 100.0% |
| `granite-docling` | `fin-04` | `finance` | ok | 87.3% | 100.0% (4/4) | — | — | — | 100.0% |
| `granite-docling` | `fin-05` | `finance` | ok | 93.4% | 100.0% (4/4) | 100.0% | — | — | 100.0% |
| `granite-docling` | `sci-01` | `science` | ok | 95.1% | 100.0% (4/4) | — | — | 8.4% | 75.0% |
| `granite-docling` | `sci-02` | `science` | ok | 97.6% | 75.0% (3/4) | 66.0% | — | 99.1% | 90.6% |
| `granite-docling` | `sci-03` | `science` | ok | 93.8% | 75.0% (3/4) | — | — | 7.3% | 90.6% |
| `granite-docling` | `sci-04` | `science` | ok | 86.4% | 100.0% (3/3) | — | — | 53.3% | 81.2% |
| `granite-docling` | `sci-05` | `science` | ok | 99.6% | 100.0% (3/3) | — | — | — | 100.0% |
| `granite-docling` | `sci-06` | `science` | ok | — | 100.0% (4/4) | — | — | — | 100.0% |
| `granite-docling` | `biz-01` | `business` | ok | 74.5% | 100.0% (4/4) | — | — | — | 87.5% |
| `granite-docling` | `biz-02` | `business` | ok | 82.0% | 100.0% (4/4) | — | — | — | 75.0% |
| `granite-docling` | `biz-03` | `business` | ok | 76.6% | 66.7% (2/3) | — | — | — | 100.0% |
| `granite-docling` | `biz-04` | `business` | ok | 68.8% | 100.0% (4/4) | — | — | — | 87.5% |
| `granite-docling` | `biz-05` | `business` | ok | — | 100.0% (4/4) | — | — | — | 100.0% |
| `granite-docling` | `diag-01` | `diagrams` | ok | — | 100.0% (4/4) | — | — | — | 62.5% |
| `granite-docling` | `diag-02` | `diagrams` | ok | — | 100.0% (4/4) | — | — | — | 62.5% |
| `granite-docling` | `diag-03` | `diagrams` | ok | 91.7% | 50.0% (2/4) | — | — | — | 87.5% |
| `granite-docling` | `diag-04` | `diagrams` | ok | 88.6% | 66.7% (2/3) | — | — | — | 100.0% |
| `granite-docling` | `diag-05` | `diagrams` | ok | 56.3% | 100.0% (3/3) | — | — | — | 83.3% |
| `granite-docling` | `pic-01` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 87.5% |
| `granite-docling` | `pic-02` | `pictures` | ok | — | 50.0% (2/4) | — | — | — | 37.5% |
| `granite-docling` | `pic-03` | `pictures` | fail/empty | — | 0.0% (0/4) | — | — | — | 0.0% |
| `granite-docling` | `pic-04` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 75.0% |
| `granite-docling` | `pic-05` | `pictures` | fail/empty | — | 0.0% (0/4) | — | — | — | 0.0% |
| `granite-docling` | `pic-06` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 87.5% |
| `granite-docling` | `pic-07` | `pictures` | ok | 77.1% | 0.0% (0/3) | — | — | — | 83.3% |
| `granite-docling` | `pic-08` | `pictures` | fail/empty | 0.0% | 0.0% (0/3) | — | — | — | 0.0% |
| `granite-docling` | `pic-09` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 87.5% |
| `granite-docling` | `synth-math-150dpi` | `math` | ok | 82.6% | — | — | — | — | — |
| `granite-docling` | `synth-math-96dpi` | `math` | ok | 82.5% | — | — | — | — | — |
| `granite-docling` | `synth-fina-150dpi` | `finance` | ok | 94.3% | — | — | — | — | — |
| `granite-docling` | `synth-fina-96dpi` | `finance` | ok | 94.0% | — | — | — | — | — |
| `granite-docling` | `synth-scie-150dpi` | `science` | ok | 89.5% | — | — | — | — | — |
| `granite-docling` | `synth-scie-96dpi` | `science` | ok | 88.8% | — | — | — | — | — |
| `granite-docling` | `synth-busi-150dpi` | `business` | ok | 87.9% | — | — | — | — | — |
| `granite-docling` | `synth-busi-96dpi` | `business` | ok | 87.9% | — | — | — | — | — |
| `granite-docling` | `synth-diag-150dpi` | `diagrams` | ok | 76.6% | — | — | — | — | — |
| `granite-docling` | `synth-diag-96dpi` | `diagrams` | ok | 74.2% | — | — | — | — | — |
| `mineru` | `math-01` | `math` | ok | 81.3% | 100.0% (4/4) | — | 86.4% | — | 93.8% |
| `mineru` | `math-02` | `math` | ok | 79.0% | 100.0% (5/5) | — | 85.0% | — | 37.5% |
| `mineru` | `math-03` | `math` | ok | 91.9% | 33.3% (1/3) | — | — | — | 100.0% |
| `mineru` | `math-04` | `math` | ok | 84.7% | 100.0% (3/3) | — | — | — | 100.0% |
| `mineru` | `math-05` | `math` | ok | 70.0% | 100.0% (4/4) | 100.0% | — | — | 93.8% |
| `mineru` | `fin-01` | `finance` | ok | 96.8% | 100.0% (3/3) | — | — | — | 50.0% |
| `mineru` | `fin-02` | `finance` | ok | 90.3% | 100.0% (4/4) | 85.3% | — | — | 100.0% |
| `mineru` | `fin-03` | `finance` | ok | 69.6% | 100.0% (3/3) | — | — | — | 87.5% |
| `mineru` | `fin-04` | `finance` | ok | 87.9% | 75.0% (3/4) | — | — | — | 37.5% |
| `mineru` | `fin-05` | `finance` | ok | 93.9% | 100.0% (4/4) | 98.3% | — | — | 77.1% |
| `mineru` | `sci-01` | `science` | ok | 93.6% | 100.0% (4/4) | — | — | 93.8% | 56.2% |
| `mineru` | `sci-02` | `science` | ok | 98.3% | 100.0% (4/4) | 100.0% | — | 99.1% | 100.0% |
| `mineru` | `sci-03` | `science` | ok | 91.2% | 75.0% (3/4) | — | — | 100.0% | 50.0% |
| `mineru` | `sci-04` | `science` | ok | 82.9% | 66.7% (2/3) | — | — | 53.3% | 0.0% |
| `mineru` | `sci-05` | `science` | ok | 97.4% | 100.0% (3/3) | — | — | — | 100.0% |
| `mineru` | `sci-06` | `science` | ok | — | 100.0% (4/4) | — | — | — | 87.5% |
| `mineru` | `biz-01` | `business` | ok | 72.6% | 100.0% (4/4) | — | — | — | 75.0% |
| `mineru` | `biz-02` | `business` | ok | 80.4% | 75.0% (3/4) | — | — | — | 37.5% |
| `mineru` | `biz-03` | `business` | ok | 74.6% | 66.7% (2/3) | — | — | — | 87.5% |
| `mineru` | `biz-04` | `business` | ok | 65.4% | 100.0% (4/4) | — | — | — | 87.5% |
| `mineru` | `biz-05` | `business` | ok | — | 100.0% (4/4) | — | — | — | 87.5% |
| `mineru` | `diag-01` | `diagrams` | ok | — | 100.0% (4/4) | — | — | — | 37.5% |
| `mineru` | `diag-02` | `diagrams` | ok | — | 75.0% (3/4) | — | — | — | 25.0% |
| `mineru` | `diag-03` | `diagrams` | ok | 92.6% | 25.0% (1/4) | — | — | — | 37.5% |
| `mineru` | `diag-04` | `diagrams` | ok | 86.5% | 100.0% (3/3) | — | — | — | 50.0% |
| `mineru` | `diag-05` | `diagrams` | ok | 64.0% | 33.3% (1/3) | — | — | — | 83.3% |
| `mineru` | `pic-01` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 25.0% |
| `mineru` | `pic-02` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 50.0% |
| `mineru` | `pic-03` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 62.5% |
| `mineru` | `pic-04` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 62.5% |
| `mineru` | `pic-05` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 75.0% |
| `mineru` | `pic-06` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 87.5% |
| `mineru` | `pic-07` | `pictures` | ok | 70.8% | 33.3% (1/3) | — | — | — | 50.0% |
| `mineru` | `pic-08` | `pictures` | ok | 52.0% | 0.0% (0/3) | — | — | — | 100.0% |
| `mineru` | `pic-09` | `pictures` | ok | — | 50.0% (2/4) | — | — | — | 62.5% |
| `mineru` | `synth-math-150dpi` | `math` | ok | 81.6% | — | — | — | — | — |
| `mineru` | `synth-math-96dpi` | `math` | ok | 82.0% | — | — | — | — | — |
| `mineru` | `synth-fina-150dpi` | `finance` | ok | 94.0% | — | — | — | — | — |
| `mineru` | `synth-fina-96dpi` | `finance` | ok | 92.4% | — | — | — | — | — |
| `mineru` | `synth-scie-150dpi` | `science` | ok | 79.8% | — | — | — | — | — |
| `mineru` | `synth-scie-96dpi` | `science` | ok | 79.8% | — | — | — | — | — |
| `mineru` | `synth-busi-150dpi` | `business` | ok | 82.6% | — | — | — | — | — |
| `mineru` | `synth-busi-96dpi` | `business` | ok | 84.3% | — | — | — | — | — |
| `mineru` | `synth-diag-150dpi` | `diagrams` | ok | 78.0% | — | — | — | — | — |
| `mineru` | `synth-diag-96dpi` | `diagrams` | ok | 74.8% | — | — | — | — | — |
| `marker` | `math-01` | `math` | ok | 87.1% | 75.0% (3/4) | — | 16.7% | — | 78.1% |
| `marker` | `math-02` | `math` | ok | 86.7% | 80.0% (4/5) | — | 53.3% | — | 66.7% |
| `marker` | `math-03` | `math` | ok | 93.7% | 33.3% (1/3) | — | — | — | 37.5% |
| `marker` | `math-04` | `math` | ok | 91.0% | 100.0% (3/3) | — | — | — | 100.0% |
| `marker` | `math-05` | `math` | ok | 67.8% | 100.0% (4/4) | 100.0% | — | — | 72.9% |
| `marker` | `fin-01` | `finance` | ok | 95.3% | 100.0% (3/3) | — | — | — | 25.0% |
| `marker` | `fin-02` | `finance` | ok | 89.2% | 100.0% (4/4) | 90.7% | — | — | 92.5% |
| `marker` | `fin-03` | `finance` | ok | 67.8% | 100.0% (3/3) | — | — | — | 87.5% |
| `marker` | `fin-04` | `finance` | ok | 85.4% | 100.0% (4/4) | — | — | — | 100.0% |
| `marker` | `fin-05` | `finance` | ok | 91.8% | 50.0% (2/4) | 98.2% | — | — | 85.4% |
| `marker` | `sci-01` | `science` | ok | 92.7% | 100.0% (4/4) | — | — | 3.0% | 75.0% |
| `marker` | `sci-02` | `science` | ok | 95.6% | 100.0% (4/4) | 78.5% | — | 100.0% | 90.6% |
| `marker` | `sci-03` | `science` | ok | 91.2% | 75.0% (3/4) | — | — | 7.3% | 84.4% |
| `marker` | `sci-04` | `science` | ok | 92.6% | 100.0% (3/3) | — | — | 100.0% | 93.8% |
| `marker` | `sci-05` | `science` | ok | 99.6% | 100.0% (3/3) | — | — | — | 100.0% |
| `marker` | `sci-06` | `science` | ok | — | 100.0% (4/4) | — | — | — | 100.0% |
| `marker` | `biz-01` | `business` | ok | 64.8% | 100.0% (4/4) | — | — | — | 87.5% |
| `marker` | `biz-02` | `business` | ok | 77.2% | 100.0% (4/4) | — | — | — | 62.5% |
| `marker` | `biz-03` | `business` | ok | 76.1% | 66.7% (2/3) | — | — | — | 87.5% |
| `marker` | `biz-04` | `business` | ok | 58.9% | 100.0% (4/4) | — | — | — | 87.5% |
| `marker` | `biz-05` | `business` | ok | — | 100.0% (4/4) | — | — | — | 100.0% |
| `marker` | `diag-01` | `diagrams` | ok | — | 100.0% (4/4) | — | — | — | 37.5% |
| `marker` | `diag-02` | `diagrams` | ok | — | 100.0% (4/4) | — | — | — | 33.3% |
| `marker` | `diag-03` | `diagrams` | ok | 93.3% | 50.0% (2/4) | — | — | — | 87.5% |
| `marker` | `diag-04` | `diagrams` | ok | 90.8% | 100.0% (3/3) | — | — | — | 75.0% |
| `marker` | `diag-05` | `diagrams` | ok | 44.3% | 100.0% (3/3) | — | — | — | 25.0% |
| `marker` | `pic-01` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 37.5% |
| `marker` | `pic-02` | `pictures` | ok | — | 50.0% (2/4) | — | — | — | 25.0% |
| `marker` | `pic-03` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 100.0% |
| `marker` | `pic-04` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 33.3% |
| `marker` | `pic-05` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 87.5% |
| `marker` | `pic-06` | `pictures` | ok | — | 50.0% (2/4) | — | — | — | 25.0% |
| `marker` | `pic-07` | `pictures` | ok | 58.8% | 33.3% (1/3) | — | — | — | 41.7% |
| `marker` | `pic-08` | `pictures` | ok | 51.1% | 0.0% (0/3) | — | — | — | 91.7% |
| `marker` | `pic-09` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 50.0% |
| `marker` | `synth-math-150dpi` | `math` | ok | 81.2% | — | — | — | — | — |
| `marker` | `synth-math-96dpi` | `math` | ok | 81.5% | — | — | — | — | — |
| `marker` | `synth-fina-150dpi` | `finance` | ok | 93.3% | — | — | — | — | — |
| `marker` | `synth-fina-96dpi` | `finance` | ok | 93.3% | — | — | — | — | — |
| `marker` | `synth-scie-150dpi` | `science` | ok | 93.9% | — | — | — | — | — |
| `marker` | `synth-scie-96dpi` | `science` | ok | 93.8% | — | — | — | — | — |
| `marker` | `synth-busi-150dpi` | `business` | ok | 88.0% | — | — | — | — | — |
| `marker` | `synth-busi-96dpi` | `business` | ok | 88.0% | — | — | — | — | — |
| `marker` | `synth-diag-150dpi` | `diagrams` | ok | 66.4% | — | — | — | — | — |
| `marker` | `synth-diag-96dpi` | `diagrams` | ok | 64.5% | — | — | — | — | — |
| `deepseek-ocr` | `math-01` | `math` | ok | 78.5% | 100.0% (4/4) | — | 100.0% | — | 100.0% |
| `deepseek-ocr` | `math-02` | `math` | ok | 83.0% | 100.0% (5/5) | — | 96.9% | — | 100.0% |
| `deepseek-ocr` | `math-03` | `math` | ok | 85.7% | 33.3% (1/3) | — | — | — | 100.0% |
| `deepseek-ocr` | `math-04` | `math` | ok | 80.0% | 100.0% (3/3) | — | — | — | 91.7% |
| `deepseek-ocr` | `math-05` | `math` | ok | 60.7% | 100.0% (4/4) | 0.0% | — | — | 77.1% |
| `deepseek-ocr` | `fin-01` | `finance` | ok | 90.2% | 100.0% (3/3) | — | — | — | 50.0% |
| `deepseek-ocr` | `fin-02` | `finance` | ok | 83.2% | 100.0% (4/4) | 0.0% | — | — | 100.0% |
| `deepseek-ocr` | `fin-03` | `finance` | ok | 58.8% | 100.0% (3/3) | — | — | — | 100.0% |
| `deepseek-ocr` | `fin-04` | `finance` | ok | 79.7% | 100.0% (4/4) | — | — | — | 87.5% |
| `deepseek-ocr` | `fin-05` | `finance` | ok | 86.9% | 100.0% (4/4) | 0.0% | — | — | 100.0% |
| `deepseek-ocr` | `sci-01` | `science` | ok | 89.9% | 100.0% (4/4) | — | — | 3.0% | 87.5% |
| `deepseek-ocr` | `sci-02` | `science` | ok | 91.0% | 100.0% (4/4) | 0.0% | — | 53.8% | 96.9% |
| `deepseek-ocr` | `sci-03` | `science` | ok | 88.0% | 100.0% (4/4) | — | — | 77.4% | 95.0% |
| `deepseek-ocr` | `sci-04` | `science` | ok | 82.8% | 66.7% (2/3) | — | — | 53.3% | 90.0% |
| `deepseek-ocr` | `sci-05` | `science` | ok | 94.4% | 100.0% (3/3) | — | — | — | 100.0% |
| `deepseek-ocr` | `sci-06` | `science` | ok | — | 100.0% (4/4) | — | — | — | 87.5% |
| `deepseek-ocr` | `biz-01` | `business` | ok | 62.9% | 100.0% (4/4) | — | — | — | 91.7% |
| `deepseek-ocr` | `biz-02` | `business` | ok | 64.9% | 100.0% (4/4) | — | — | — | 75.0% |
| `deepseek-ocr` | `biz-03` | `business` | ok | 71.2% | 66.7% (2/3) | — | — | — | 100.0% |
| `deepseek-ocr` | `biz-04` | `business` | ok | 60.9% | 100.0% (4/4) | — | — | — | 100.0% |
| `deepseek-ocr` | `biz-05` | `business` | ok | — | 100.0% (4/4) | — | — | — | 100.0% |
| `deepseek-ocr` | `diag-01` | `diagrams` | ok | — | 100.0% (4/4) | — | — | — | 62.5% |
| `deepseek-ocr` | `diag-02` | `diagrams` | ok | — | 75.0% (3/4) | — | — | — | 100.0% |
| `deepseek-ocr` | `diag-03` | `diagrams` | ok | 85.3% | 50.0% (2/4) | — | — | — | 87.5% |
| `deepseek-ocr` | `diag-04` | `diagrams` | ok | 82.5% | 33.3% (1/3) | — | — | — | 100.0% |
| `deepseek-ocr` | `diag-05` | `diagrams` | ok | 56.0% | 33.3% (1/3) | — | — | — | 58.3% |
| `deepseek-ocr` | `pic-01` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 62.5% |
| `deepseek-ocr` | `pic-02` | `pictures` | ok | — | 50.0% (2/4) | — | — | — | 37.5% |
| `deepseek-ocr` | `pic-03` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 87.5% |
| `deepseek-ocr` | `pic-04` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 75.0% |
| `deepseek-ocr` | `pic-05` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 100.0% |
| `deepseek-ocr` | `pic-06` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 87.5% |
| `deepseek-ocr` | `pic-07` | `pictures` | ok | 27.8% | 0.0% (0/3) | — | — | — | 25.0% |
| `deepseek-ocr` | `pic-08` | `pictures` | ok | 45.1% | 0.0% (0/3) | — | — | — | 91.7% |
| `deepseek-ocr` | `pic-09` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 62.5% |
| `deepseek-ocr` | `synth-math-150dpi` | `math` | ok | 76.3% | — | — | — | — | — |
| `deepseek-ocr` | `synth-math-96dpi` | `math` | ok | 78.3% | — | — | — | — | — |
| `deepseek-ocr` | `synth-fina-150dpi` | `finance` | ok | 86.0% | — | — | — | — | — |
| `deepseek-ocr` | `synth-fina-96dpi` | `finance` | ok | 86.5% | — | — | — | — | — |
| `deepseek-ocr` | `synth-scie-150dpi` | `science` | ok | 89.1% | — | — | — | — | — |
| `deepseek-ocr` | `synth-scie-96dpi` | `science` | ok | 90.3% | — | — | — | — | — |
| `deepseek-ocr` | `synth-busi-150dpi` | `business` | ok | 86.2% | — | — | — | — | — |
| `deepseek-ocr` | `synth-busi-96dpi` | `business` | ok | 86.2% | — | — | — | — | — |
| `deepseek-ocr` | `synth-diag-150dpi` | `diagrams` | ok | 44.5% | — | — | — | — | — |
| `deepseek-ocr` | `synth-diag-96dpi` | `diagrams` | ok | 43.3% | — | — | — | — | — |
| `paddleocr` | `math-01` | `math` | ok | 79.0% | 100.0% (4/4) | — | 100.0% | — | 81.2% |
| `paddleocr` | `math-02` | `math` | ok | 62.4% | 40.0% (2/5) | — | 96.9% | — | 47.2% |
| `paddleocr` | `math-03` | `math` | ok | 90.7% | 33.3% (1/3) | — | — | — | 100.0% |
| `paddleocr` | `math-04` | `math` | ok | 81.2% | 33.3% (1/3) | — | — | — | 37.5% |
| `paddleocr` | `math-05` | `math` | ok | 62.4% | 100.0% (4/4) | 38.9% | — | — | 64.6% |
| `paddleocr` | `fin-01` | `finance` | ok | 94.6% | 100.0% (3/3) | — | — | — | 62.5% |
| `paddleocr` | `fin-02` | `finance` | ok | 82.6% | 50.0% (2/4) | 80.9% | — | — | 71.7% |
| `paddleocr` | `fin-03` | `finance` | ok | 58.4% | 33.3% (1/3) | — | — | — | 62.5% |
| `paddleocr` | `fin-04` | `finance` | ok | 58.0% | 25.0% (1/4) | — | — | — | 25.0% |
| `paddleocr` | `fin-05` | `finance` | ok | 70.8% | 75.0% (3/4) | 92.4% | — | — | 75.0% |
| `paddleocr` | `sci-01` | `science` | ok | 88.7% | 100.0% (4/4) | — | — | 64.3% | 75.0% |
| `paddleocr` | `sci-02` | `science` | ok | 93.9% | 100.0% (4/4) | 71.4% | — | 69.7% | 90.6% |
| `paddleocr` | `sci-03` | `science` | ok | 85.9% | 100.0% (4/4) | — | — | 63.9% | 63.7% |
| `paddleocr` | `sci-04` | `science` | ok | 80.2% | 100.0% (3/3) | — | — | 100.0% | 60.0% |
| `paddleocr` | `sci-05` | `science` | ok | 96.9% | 100.0% (3/3) | — | — | — | 75.0% |
| `paddleocr` | `sci-06` | `science` | ok | — | 0.0% (0/4) | — | — | — | 12.5% |
| `paddleocr` | `biz-01` | `business` | ok | 60.9% | 100.0% (4/4) | — | — | — | 37.5% |
| `paddleocr` | `biz-02` | `business` | ok | 66.7% | 100.0% (4/4) | — | — | — | 50.0% |
| `paddleocr` | `biz-03` | `business` | ok | 68.7% | 33.3% (1/3) | — | — | — | 37.5% |
| `paddleocr` | `biz-04` | `business` | ok | 47.0% | 50.0% (2/4) | — | — | — | 12.5% |
| `paddleocr` | `biz-05` | `business` | ok | — | 75.0% (3/4) | — | — | — | 37.5% |
| `paddleocr` | `diag-01` | `diagrams` | ok | — | 25.0% (1/4) | — | — | — | 25.0% |
| `paddleocr` | `diag-02` | `diagrams` | ok | — | 25.0% (1/4) | — | — | — | 50.0% |
| `paddleocr` | `diag-03` | `diagrams` | ok | 90.0% | 50.0% (2/4) | — | — | — | 37.5% |
| `paddleocr` | `diag-04` | `diagrams` | ok | 91.1% | 33.3% (1/3) | — | — | — | 37.5% |
| `paddleocr` | `diag-05` | `diagrams` | ok | 55.1% | 33.3% (1/3) | — | — | — | 25.0% |
| `paddleocr` | `pic-01` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 8.3% |
| `paddleocr` | `pic-02` | `pictures` | ok | — | 50.0% (2/4) | — | — | — | 37.5% |
| `paddleocr` | `pic-03` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 62.5% |
| `paddleocr` | `pic-04` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 50.0% |
| `paddleocr` | `pic-05` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 87.5% |
| `paddleocr` | `pic-06` | `pictures` | ok | — | 50.0% (2/4) | — | — | — | 50.0% |
| `paddleocr` | `pic-07` | `pictures` | ok | 57.1% | 0.0% (0/3) | — | — | — | 25.0% |
| `paddleocr` | `pic-08` | `pictures` | ok | 38.1% | 33.3% (1/3) | — | — | — | 58.3% |
| `paddleocr` | `pic-09` | `pictures` | ok | — | 50.0% (2/4) | — | — | — | 37.5% |
| `paddleocr` | `synth-math-150dpi` | `math` | ok | 71.7% | — | — | — | — | — |
| `paddleocr` | `synth-math-96dpi` | `math` | ok | 69.0% | — | — | — | — | — |
| `paddleocr` | `synth-fina-150dpi` | `finance` | ok | 82.7% | — | — | — | — | — |
| `paddleocr` | `synth-fina-96dpi` | `finance` | ok | 78.5% | — | — | — | — | — |
| `paddleocr` | `synth-scie-150dpi` | `science` | ok | 81.2% | — | — | — | — | — |
| `paddleocr` | `synth-scie-96dpi` | `science` | ok | 78.4% | — | — | — | — | — |
| `paddleocr` | `synth-busi-150dpi` | `business` | ok | 80.8% | — | — | — | — | — |
| `paddleocr` | `synth-busi-96dpi` | `business` | ok | 82.8% | — | — | — | — | — |
| `paddleocr` | `synth-diag-150dpi` | `diagrams` | ok | 61.6% | — | — | — | — | — |
| `paddleocr` | `synth-diag-96dpi` | `diagrams` | ok | 62.0% | — | — | — | — | — |
| `docling` | `math-01` | `math` | ok | 88.3% | 75.0% (3/4) | — | 0.0% | — | 86.5% |
| `docling` | `math-02` | `math` | ok | 87.2% | 60.0% (3/5) | — | 0.0% | — | 58.3% |
| `docling` | `math-03` | `math` | ok | 93.2% | 33.3% (1/3) | — | — | — | 58.3% |
| `docling` | `math-04` | `math` | ok | 89.1% | 100.0% (3/3) | — | — | — | 87.5% |
| `docling` | `math-05` | `math` | ok | 68.0% | 100.0% (4/4) | 100.0% | — | — | 68.8% |
| `docling` | `fin-01` | `finance` | ok | 96.3% | 100.0% (3/3) | — | — | — | 50.0% |
| `docling` | `fin-02` | `finance` | ok | 88.7% | 100.0% (4/4) | 31.2% | — | — | 56.7% |
| `docling` | `fin-03` | `finance` | ok | 67.7% | 100.0% (3/3) | — | — | — | 100.0% |
| `docling` | `fin-04` | `finance` | ok | 87.8% | 100.0% (4/4) | — | — | — | 100.0% |
| `docling` | `fin-05` | `finance` | ok | 93.5% | 50.0% (2/4) | 100.0% | — | — | 46.9% |
| `docling` | `sci-01` | `science` | ok | 94.1% | 100.0% (4/4) | — | — | 4.8% | 75.0% |
| `docling` | `sci-02` | `science` | ok | 98.6% | 50.0% (2/4) | 97.2% | — | 99.1% | 50.0% |
| `docling` | `sci-03` | `science` | ok | 92.6% | 100.0% (4/4) | — | — | 7.3% | 93.8% |
| `docling` | `sci-04` | `science` | ok | 84.7% | 100.0% (3/3) | — | — | 76.7% | 87.5% |
| `docling` | `sci-05` | `science` | ok | 98.8% | 33.3% (1/3) | — | — | — | 50.0% |
| `docling` | `sci-06` | `science` | ok | — | 100.0% (4/4) | — | — | — | 62.5% |
| `docling` | `biz-01` | `business` | ok | 74.1% | 100.0% (4/4) | — | — | — | 87.5% |
| `docling` | `biz-02` | `business` | ok | 64.9% | 100.0% (4/4) | — | — | — | 62.5% |
| `docling` | `biz-03` | `business` | ok | 70.7% | 66.7% (2/3) | — | — | — | 100.0% |
| `docling` | `biz-04` | `business` | ok | 63.4% | 100.0% (4/4) | — | — | — | 100.0% |
| `docling` | `biz-05` | `business` | ok | — | 0.0% (0/4) | — | — | — | 0.0% |
| `docling` | `diag-01` | `diagrams` | ok | — | 25.0% (1/4) | — | — | — | 0.0% |
| `docling` | `diag-02` | `diagrams` | ok | — | 25.0% (1/4) | — | — | — | 0.0% |
| `docling` | `diag-03` | `diagrams` | ok | 91.8% | 50.0% (2/4) | — | — | — | 87.5% |
| `docling` | `diag-04` | `diagrams` | ok | 89.1% | 100.0% (3/3) | — | — | — | 75.0% |
| `docling` | `diag-05` | `diagrams` | ok | 55.7% | 100.0% (3/3) | — | — | — | 75.0% |
| `docling` | `pic-01` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 12.5% |
| `docling` | `pic-02` | `pictures` | ok | — | 50.0% (2/4) | — | — | — | 37.5% |
| `docling` | `pic-03` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 100.0% |
| `docling` | `pic-04` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 50.0% |
| `docling` | `pic-05` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 87.5% |
| `docling` | `pic-06` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 62.5% |
| `docling` | `pic-07` | `pictures` | ok | 32.6% | 0.0% (0/3) | — | — | — | 25.0% |
| `docling` | `pic-08` | `pictures` | ok | 50.0% | 33.3% (1/3) | — | — | — | 33.3% |
| `docling` | `pic-09` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 62.5% |
| `docling` | `synth-math-150dpi` | `math` | ok | 82.0% | — | — | — | — | — |
| `docling` | `synth-math-96dpi` | `math` | ok | 76.8% | — | — | — | — | — |
| `docling` | `synth-fina-150dpi` | `finance` | ok | 80.9% | — | — | — | — | — |
| `docling` | `synth-fina-96dpi` | `finance` | ok | 88.8% | — | — | — | — | — |
| `docling` | `synth-scie-150dpi` | `science` | ok | 80.7% | — | — | — | — | — |
| `docling` | `synth-scie-96dpi` | `science` | ok | 78.4% | — | — | — | — | — |
| `docling` | `synth-busi-150dpi` | `business` | ok | 87.7% | — | — | — | — | — |
| `docling` | `synth-busi-96dpi` | `business` | ok | 87.8% | — | — | — | — | — |
| `docling` | `synth-diag-150dpi` | `diagrams` | ok | 55.3% | — | — | — | — | — |
| `docling` | `synth-diag-96dpi` | `diagrams` | ok | 53.5% | — | — | — | — | — |
| `pymupdf4llm` | `math-01` | `math` | ok | 94.3% | 75.0% (3/4) | — | 0.0% | — | 80.2% |
| `pymupdf4llm` | `math-02` | `math` | ok | 91.8% | 60.0% (3/5) | — | 0.0% | — | 66.7% |
| `pymupdf4llm` | `math-03` | `math` | ok | 93.8% | 100.0% (3/3) | — | — | — | 91.7% |
| `pymupdf4llm` | `math-04` | `math` | ok | 91.5% | 100.0% (3/3) | — | — | — | 87.5% |
| `pymupdf4llm` | `math-05` | `math` | ok | 69.5% | 100.0% (4/4) | 98.0% | — | — | 100.0% |
| `pymupdf4llm` | `fin-01` | `finance` | ok | 97.6% | 100.0% (3/3) | — | — | — | 100.0% |
| `pymupdf4llm` | `fin-02` | `finance` | ok | 93.0% | 100.0% (4/4) | 92.1% | — | — | 77.5% |
| `pymupdf4llm` | `fin-03` | `finance` | ok | 70.9% | 100.0% (3/3) | — | — | — | 100.0% |
| `pymupdf4llm` | `fin-04` | `finance` | ok | 89.1% | 75.0% (3/4) | — | — | — | 100.0% |
| `pymupdf4llm` | `fin-05` | `finance` | ok | 92.1% | 100.0% (4/4) | 99.5% | — | — | 89.6% |
| `pymupdf4llm` | `sci-01` | `science` | ok | 88.7% | 75.0% (3/4) | — | — | — | 87.5% |
| `pymupdf4llm` | `sci-02` | `science` | ok | 98.8% | 100.0% (4/4) | 96.9% | — | — | 100.0% |
| `pymupdf4llm` | `sci-03` | `science` | ok | 95.4% | 100.0% (4/4) | — | — | — | 97.5% |
| `pymupdf4llm` | `sci-04` | `science` | ok | 93.1% | 100.0% (3/3) | — | — | — | 81.2% |
| `pymupdf4llm` | `sci-05` | `science` | ok | 99.5% | 100.0% (3/3) | — | — | — | 100.0% |
| `pymupdf4llm` | `sci-06` | `science` | fail/empty | — | 0.0% (0/4) | — | — | — | 0.0% |
| `pymupdf4llm` | `biz-01` | `business` | ok | 72.5% | 75.0% (3/4) | — | — | — | 100.0% |
| `pymupdf4llm` | `biz-02` | `business` | ok | 77.7% | 75.0% (3/4) | — | — | — | 62.5% |
| `pymupdf4llm` | `biz-03` | `business` | ok | 80.8% | 100.0% (3/3) | — | — | — | 100.0% |
| `pymupdf4llm` | `biz-04` | `business` | ok | 62.9% | 75.0% (3/4) | — | — | — | 75.0% |
| `pymupdf4llm` | `biz-05` | `business` | ok | — | 0.0% (0/4) | — | — | — | 0.0% |
| `pymupdf4llm` | `diag-01` | `diagrams` | fail/empty | — | 0.0% (0/4) | — | — | — | 0.0% |
| `pymupdf4llm` | `diag-02` | `diagrams` | fail/empty | — | 0.0% (0/4) | — | — | — | 0.0% |
| `pymupdf4llm` | `diag-03` | `diagrams` | ok | 94.7% | 100.0% (4/4) | — | — | — | 100.0% |
| `pymupdf4llm` | `diag-04` | `diagrams` | ok | 92.3% | 100.0% (3/3) | — | — | — | 75.0% |
| `pymupdf4llm` | `diag-05` | `diagrams` | ok | 61.9% | 100.0% (3/3) | — | — | — | 75.0% |
| `pymupdf4llm` | `pic-01` | `pictures` | fail/empty | — | 0.0% (0/4) | — | — | — | 0.0% |
| `pymupdf4llm` | `pic-02` | `pictures` | fail/empty | — | 0.0% (0/4) | — | — | — | 0.0% |
| `pymupdf4llm` | `pic-03` | `pictures` | fail/empty | — | 0.0% (0/4) | — | — | — | 0.0% |
| `pymupdf4llm` | `pic-04` | `pictures` | fail/empty | — | 0.0% (0/4) | — | — | — | 0.0% |
| `pymupdf4llm` | `pic-05` | `pictures` | fail/empty | — | 0.0% (0/4) | — | — | — | 0.0% |
| `pymupdf4llm` | `pic-06` | `pictures` | fail/empty | — | 0.0% (0/4) | — | — | — | 0.0% |
| `pymupdf4llm` | `pic-07` | `pictures` | ok | 58.8% | 100.0% (3/3) | — | — | — | 58.3% |
| `pymupdf4llm` | `pic-08` | `pictures` | ok | 53.0% | 33.3% (1/3) | — | — | — | 50.0% |
| `pymupdf4llm` | `pic-09` | `pictures` | fail/empty | — | 0.0% (0/4) | — | — | — | 0.0% |
| `pymupdf4llm` | `synth-math-150dpi` | `math` | fail/empty | 0.0% | — | — | — | — | — |
| `pymupdf4llm` | `synth-math-96dpi` | `math` | fail/empty | 0.0% | — | — | — | — | — |
| `pymupdf4llm` | `synth-fina-150dpi` | `finance` | fail/empty | 0.0% | — | — | — | — | — |
| `pymupdf4llm` | `synth-fina-96dpi` | `finance` | fail/empty | 0.0% | — | — | — | — | — |
| `pymupdf4llm` | `synth-scie-150dpi` | `science` | fail/empty | 0.0% | — | — | — | — | — |
| `pymupdf4llm` | `synth-scie-96dpi` | `science` | fail/empty | 0.0% | — | — | — | — | — |
| `pymupdf4llm` | `synth-busi-150dpi` | `business` | fail/empty | 0.0% | — | — | — | — | — |
| `pymupdf4llm` | `synth-busi-96dpi` | `business` | fail/empty | 0.0% | — | — | — | — | — |
| `pymupdf4llm` | `synth-diag-150dpi` | `diagrams` | fail/empty | 0.0% | — | — | — | — | — |
| `pymupdf4llm` | `synth-diag-96dpi` | `diagrams` | fail/empty | 0.0% | — | — | — | — | — |
| `grobid` | `math-01` | `math` | skipped | — | — | — | — | — | — |
| `grobid` | `math-02` | `math` | skipped | — | — | — | — | — | — |
| `grobid` | `math-03` | `math` | skipped | — | — | — | — | — | — |
| `grobid` | `math-04` | `math` | skipped | — | — | — | — | — | — |
| `grobid` | `math-05` | `math` | skipped | — | — | — | — | — | — |
| `grobid` | `fin-01` | `finance` | skipped | — | — | — | — | — | — |
| `grobid` | `fin-02` | `finance` | skipped | — | — | — | — | — | — |
| `grobid` | `fin-03` | `finance` | skipped | — | — | — | — | — | — |
| `grobid` | `fin-04` | `finance` | skipped | — | — | — | — | — | — |
| `grobid` | `fin-05` | `finance` | skipped | — | — | — | — | — | — |
| `grobid` | `sci-01` | `science` | ok | 5.6% | 0.0% (0/4) | — | — | 90.1% | 0.0% |
| `grobid` | `sci-02` | `science` | ok | 8.9% | 0.0% (0/4) | 0.0% | — | 94.6% | 0.0% |
| `grobid` | `sci-03` | `science` | ok | 6.7% | 0.0% (0/4) | — | — | 56.2% | 25.0% |
| `grobid` | `sci-04` | `science` | ok | 11.6% | 0.0% (0/3) | — | — | 30.0% | 0.0% |
| `grobid` | `sci-05` | `science` | fail/empty | 0.0% | 0.0% (0/3) | — | — | — | 0.0% |
| `grobid` | `sci-06` | `science` | fail/empty | — | 0.0% (0/4) | — | — | — | 0.0% |
| `grobid` | `biz-01` | `business` | skipped | — | — | — | — | — | — |
| `grobid` | `biz-02` | `business` | skipped | — | — | — | — | — | — |
| `grobid` | `biz-03` | `business` | skipped | — | — | — | — | — | — |
| `grobid` | `biz-04` | `business` | skipped | — | — | — | — | — | — |
| `grobid` | `biz-05` | `business` | skipped | — | — | — | — | — | — |
| `grobid` | `diag-01` | `diagrams` | skipped | — | — | — | — | — | — |
| `grobid` | `diag-02` | `diagrams` | skipped | — | — | — | — | — | — |
| `grobid` | `diag-03` | `diagrams` | skipped | — | — | — | — | — | — |
| `grobid` | `diag-04` | `diagrams` | skipped | — | — | — | — | — | — |
| `grobid` | `diag-05` | `diagrams` | skipped | — | — | — | — | — | — |
| `grobid` | `pic-01` | `pictures` | skipped | — | — | — | — | — | — |
| `grobid` | `pic-02` | `pictures` | skipped | — | — | — | — | — | — |
| `grobid` | `pic-03` | `pictures` | skipped | — | — | — | — | — | — |
| `grobid` | `pic-04` | `pictures` | skipped | — | — | — | — | — | — |
| `grobid` | `pic-05` | `pictures` | skipped | — | — | — | — | — | — |
| `grobid` | `pic-06` | `pictures` | skipped | — | — | — | — | — | — |
| `grobid` | `pic-07` | `pictures` | skipped | — | — | — | — | — | — |
| `grobid` | `pic-08` | `pictures` | skipped | — | — | — | — | — | — |
| `grobid` | `pic-09` | `pictures` | skipped | — | — | — | — | — | — |
| `grobid` | `synth-math-150dpi` | `math` | skipped | — | — | — | — | — | — |
| `grobid` | `synth-math-96dpi` | `math` | skipped | — | — | — | — | — | — |
| `grobid` | `synth-fina-150dpi` | `finance` | skipped | — | — | — | — | — | — |
| `grobid` | `synth-fina-96dpi` | `finance` | skipped | — | — | — | — | — | — |
| `grobid` | `synth-scie-150dpi` | `science` | skipped | — | — | — | — | — | — |
| `grobid` | `synth-scie-96dpi` | `science` | skipped | — | — | — | — | — | — |
| `grobid` | `synth-busi-150dpi` | `business` | skipped | — | — | — | — | — | — |
| `grobid` | `synth-busi-96dpi` | `business` | skipped | — | — | — | — | — | — |
| `grobid` | `synth-diag-150dpi` | `diagrams` | skipped | — | — | — | — | — | — |
| `grobid` | `synth-diag-96dpi` | `diagrams` | skipped | — | — | — | — | — | — |
