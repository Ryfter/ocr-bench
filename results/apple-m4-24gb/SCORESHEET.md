# ocr-bench Report — `apple-m4-24gb`

- **Timestamp (UTC):** 2026-12-12T13:59:25.406924+00:00
- **Hardware:** Apple M4, 24 GB unified memory, macOS 27.2.1
- **Offline conversion mode:** `True` (`HF_DATASETS_OFFLINE=1`, `HF_HUB_OFFLINE=1`, `MINERU_MODEL_SOURCE=local`, `OCR_BENCH_OFFLINE=1`, `PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True`, `TRANSFORMERS_OFFLINE=1`)
- **Methodology:** See `docs/METHODOLOGY.md` (weights renormalized automatically over active metrics).
- **Regenerate:** `ocr-bench report --run results/apple-m4-24gb --out results/apple-m4-24gb/SCORESHEET.md` (reads only `scores.json`).

## 1. Overall Weighted Leaderboard

| Rank | Engine | Overall (0–100) | Checks% | Synth OCR% | Text Sim% | Struct/Math% | VLM Judge% | Fail/Empty% | Warm s/p | Total Wall | Peak Mem Δ |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **Granite-Docling V2 2B** (`granite-docling`) | **87.5** | 87.7% | 85.9% | 83.3% | 91.6% | 84.0% | 0.0% | 22.81s | 2h 42m | +5499 MB (RSS) |
| 2 | **MinerU 2.5** (`mineru`) | **81.5** | 80.8% | 80.9% | 80.1% | 90.4% | 65.1% | 0.0% | — | 11m 47s | +5482 MB (RSS) |
| 3 | **Marker (Surya)** (`marker`) | **78.7** | 81.5% | 84.4% | 81.5% | 58.6% | 72.5% | 0.0% | 0.26s | 1m 46s | +2459 MB (RSS) |
| 4 | **DeepSeek-OCR (Ollama)** (`deepseek-ocr`) | **76.8** | 83.9% | 77.0% | 74.6% | 49.2% | 84.4% | 0.0% | 13.28s | 1h 35m | +3159 MB (RSS) |
| 5 | **PyMuPDF4LLM (CPU baseline)** (`pymupdf4llm`) | **71.7** | 76.1% | 67.5% | 82.6% | 48.3% | 69.0% | 0.0% | 0.39s | 3m 0s | +2336 MB (RSS) |
| 6 | **Docling Standard** (`docling`) | **70.5** | 73.9% | 76.7% | 80.0% | 41.1% | 61.7% | 0.0% | 2.57s | 11m 25s | +6214 MB (RSS) |
| 7 | **PaddleOCR PP-StructureV3** (`paddleocr`) | **69.2** | 60.8% | 74.7% | 71.8% | 84.9% | 46.6% | 4.4% | 26.63s | 7h 26m | +18608 MB (RSS) |

> **Memory:** `(RSS)` is the runner process tree's peak resident memory on unified memory (plus the Ollama server's growth for Ollama engines). It is not comparable 1:1 with a CUDA VRAM delta. See `docs/METHODOLOGY.md`.

> **Check scope:** `mineru` wrote no per-page output, so its unit checks were scored against the whole document. Every other engine is scored per page. See `docs/METHODOLOGY.md`.

## 2. Per-Specialty Winner Matrix

`pictures` is the image cheat-sheet set (visual cheat sheets, field cards, and other image-only layouts). GROBID is omitted here and scored only under scholarly references.

| Specialty | Winner | `granite-docling` | `mineru` | `marker` | `deepseek-ocr` | `pymupdf4llm` | `docling` | `paddleocr` |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `math` | **granite-docling** (90.8) | 90.8 | 86.5 | 66.7 | 83.5 | 64.3 | 60.0 | 74.8 |
| `finance` | **pymupdf4llm** (93.9) | 92.7 | 89.6 | 90.8 | 67.8 | 93.9 | 80.8 | 72.4 |
| `science` | **mineru** (88.6) | 80.9 | 88.6 | 86.1 | 78.6 | 87.4 | 77.1 | 79.2 |
| `business` | **granite-docling** (89.5) | 89.5 | 83.9 | 87.8 | 87.3 | 68.6 | 77.2 | 70.3 |
| `diagrams` | **granite-docling** (81.3) | 81.3 | 66.6 | 71.0 | 66.6 | 63.3 | 58.7 | 47.6 |
| `pictures` | **granite-docling** (75.5) | 75.5 | 60.1 | 65.5 | 66.3 | 56.0 | 62.3 | 46.9 |

## 3. Speed & Peak Memory

| Engine | Backend | Docs | Pages | Total Wall | Cold Wall | Cold s/p | Warm Med s/p | Warm Mean s/p | Peak Mem Δ | Peak Raw VRAM |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Granite-Docling V2 2B | `docling-vlm-mlx:ibm-granite/granite-docling-v2-2b-mlx` | 45 | 423 | 2h 42m | 390.71s | 26.05s | 22.81s | 24.46s | +5499 MB (RSS) | — |
| MinerU 2.5 | `mineru-pipeline` | 45 | 423 | 11m 47s | 21.34s | 1.42s | — | — | +5482 MB (RSS) | — |
| Marker (Surya) | `marker-surya-mps` | 45 | 423 | 1m 46s | 5.92s | 0.40s | 0.26s | 0.27s | +2459 MB (RSS) | — |
| DeepSeek-OCR (Ollama) | `ollama:deepseek-ocr:latest` | 45 | 423 | 1h 35m | 172.99s | 11.53s | 13.28s | 15.94s | +3159 MB (RSS) | — |
| PyMuPDF4LLM (CPU baseline) | `pymupdf4llm-cpu` | 45 | 423 | 3m 0s | 2.33s | 0.16s | 0.39s | 0.56s | +2336 MB (RSS) | — |
| Docling Standard | `docling-standard-mps` | 45 | 423 | 11m 25s | 15.31s | 1.02s | 2.57s | 2.44s | +6214 MB (RSS) | — |
| PaddleOCR PP-StructureV3 | `paddleocr-ppstructurev3-cpu` | 45 | 423 | 7h 26m | 603.50s | 40.23s | 26.63s | 56.56s | +18608 MB (RSS) | — |

## 4. Synthetic Stress Set (Image-Only, 1.5° Skew + Noise/JPEG)

| Engine | 150 DPI Sim% | 150 DPI CER% | 96 DPI Sim% | 96 DPI CER% | Degradation Δ (96−150) |
|---|---:|---:|---:|---:|---:|
| PyMuPDF4LLM (CPU baseline) | 66.4% | 36.6% | 68.6% | 32.4% | +2.3 pts |
| DeepSeek-OCR (Ollama) | 76.7% | 28.1% | 77.4% | 28.9% | +0.7 pts |
| Docling Standard | 77.5% | 22.9% | 75.9% | 24.4% | -1.5 pts |
| Granite-Docling V2 2B | 86.2% | 14.1% | 85.7% | 14.7% | -0.5 pts |
| Marker (Surya) | 84.5% | 16.6% | 84.2% | 16.9% | -0.3 pts |
| MinerU 2.5 | 80.3% | 21.2% | 81.5% | 19.1% | +1.2 pts |
| PaddleOCR PP-StructureV3 | 75.6% | 24.8% | 73.8% | 26.7% | -1.8 pts |

## 5. Scholarly Reference Extraction (`science` docs)

| Engine | Scope | Docs | Ref Score% | Count Recall% | Anchor Fidelity% |
|---|---|---:|---:|---:|---:|
| MinerU 2.5 | full-doc | 4 | 86.6% | 94.0% | 83.3% |
| PaddleOCR PP-StructureV3 | full-doc | 4 | 75.1% | 71.3% | 76.7% |
| Marker (Surya) | full-doc | 4 | 52.6% | 52.6% | 52.5% |
| Docling Standard | full-doc | 4 | 47.0% | 51.9% | 44.9% |
| DeepSeek-OCR (Ollama) | full-doc | 4 | 46.9% | 58.1% | 42.1% |
| Granite-Docling V2 2B | full-doc | 4 | 42.0% | 53.3% | 37.2% |

## 6. Unit-Test Check Pass Rate by Type (olmOCR-Bench Style)

| Engine | Overall Checks% | Present% | Absent% | Order% | Table Cell% | Math% |
|---|---:|---:|---:|---:|---:|---:|
| Granite-Docling V2 2B | 87.7% | 90.1% | 100.0% | 82.9% | 60.0% | 100.0% |
| MinerU 2.5 | 80.8% | 85.2% | 50.0% | 71.4% | 100.0% | 100.0% |
| Marker (Surya) | 81.5% | 86.4% | 100.0% | 74.3% | 80.0% | 0.0% |
| DeepSeek-OCR (Ollama) | 83.9% | 85.2% | 100.0% | 74.3% | 100.0% | 100.0% |
| PyMuPDF4LLM (CPU baseline) | 76.1% | 82.7% | 16.7% | 74.3% | 100.0% | 0.0% |
| Docling Standard | 73.9% | 77.8% | 100.0% | 62.9% | 100.0% | 0.0% |
| PaddleOCR PP-StructureV3 | 60.8% | 63.0% | 100.0% | 40.0% | 100.0% | 100.0% |

## 7. Per-Document Diagnostic Breakdown

| Engine | Doc | Specialty | Status | Text Sim% | Checks% | TEDS-lite% | Math% | Ref% | VLM Judge% |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `granite-docling` | `math-01` | `math` | ok | 87.8% | 100.0% (4/4) | — | 100.0% | — | 93.8% |
| `granite-docling` | `math-02` | `math` | ok | 88.4% | 100.0% (5/5) | — | 96.9% | — | 94.4% |
| `granite-docling` | `math-03` | `math` | ok | 92.6% | 33.3% (1/3) | — | — | — | 50.0% |
| `granite-docling` | `math-04` | `math` | ok | 85.6% | 100.0% (3/3) | — | — | — | 100.0% |
| `granite-docling` | `math-05` | `math` | ok | 68.2% | 100.0% (4/4) | 100.0% | — | — | 100.0% |
| `granite-docling` | `fin-01` | `finance` | ok | 96.7% | 100.0% (3/3) | — | — | — | 50.0% |
| `granite-docling` | `fin-02` | `finance` | ok | 90.6% | 100.0% (4/4) | 73.0% | — | — | 87.5% |
| `granite-docling` | `fin-03` | `finance` | ok | 69.1% | 100.0% (3/3) | — | — | — | 100.0% |
| `granite-docling` | `fin-04` | `finance` | ok | 87.3% | 100.0% (4/4) | — | — | — | 100.0% |
| `granite-docling` | `fin-05` | `finance` | ok | 93.5% | 100.0% (4/4) | 100.0% | — | — | 100.0% |
| `granite-docling` | `sci-01` | `science` | ok | 95.1% | 100.0% (4/4) | — | — | 8.4% | 75.0% |
| `granite-docling` | `sci-02` | `science` | ok | 97.6% | 75.0% (3/4) | 66.0% | — | 99.1% | 90.6% |
| `granite-docling` | `sci-03` | `science` | ok | 93.9% | 75.0% (3/4) | — | — | 7.3% | 87.5% |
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
| `granite-docling` | `diag-05` | `diagrams` | ok | 56.4% | 100.0% (3/3) | — | — | — | 83.3% |
| `granite-docling` | `pic-01` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 87.5% |
| `granite-docling` | `pic-02` | `pictures` | ok | — | 50.0% (2/4) | — | — | — | 37.5% |
| `granite-docling` | `pic-03` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 50.0% |
| `granite-docling` | `pic-04` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 75.0% |
| `granite-docling` | `pic-05` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 87.5% |
| `granite-docling` | `pic-06` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 87.5% |
| `granite-docling` | `pic-07` | `pictures` | ok | 77.1% | 0.0% (0/3) | — | — | — | 58.3% |
| `granite-docling` | `pic-08` | `pictures` | ok | 51.0% | 33.3% (1/3) | — | — | — | 100.0% |
| `granite-docling` | `pic-09` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 100.0% |
| `granite-docling` | `synth-math-150dpi` | `math` | ok | 82.6% | — | — | — | — | — |
| `granite-docling` | `synth-math-96dpi` | `math` | ok | 82.4% | — | — | — | — | — |
| `granite-docling` | `synth-fina-150dpi` | `finance` | ok | 94.3% | — | — | — | — | — |
| `granite-docling` | `synth-fina-96dpi` | `finance` | ok | 94.0% | — | — | — | — | — |
| `granite-docling` | `synth-scie-150dpi` | `science` | ok | 88.7% | — | — | — | — | — |
| `granite-docling` | `synth-scie-96dpi` | `science` | ok | 88.8% | — | — | — | — | — |
| `granite-docling` | `synth-busi-150dpi` | `business` | ok | 88.0% | — | — | — | — | — |
| `granite-docling` | `synth-busi-96dpi` | `business` | ok | 87.9% | — | — | — | — | — |
| `granite-docling` | `synth-diag-150dpi` | `diagrams` | ok | 77.4% | — | — | — | — | — |
| `granite-docling` | `synth-diag-96dpi` | `diagrams` | ok | 75.3% | — | — | — | — | — |
| `mineru` | `math-01` | `math` | ok | 81.6% | 100.0% (4/4) | — | 86.4% | — | 81.2% |
| `mineru` | `math-02` | `math` | ok | 76.9% | 100.0% (5/5) | — | 83.3% | — | 56.9% |
| `mineru` | `math-03` | `math` | ok | 92.2% | 33.3% (1/3) | — | — | — | 100.0% |
| `mineru` | `math-04` | `math` | ok | 84.5% | 100.0% (3/3) | — | — | — | 100.0% |
| `mineru` | `math-05` | `math` | ok | 70.0% | 100.0% (4/4) | 100.0% | — | — | 93.8% |
| `mineru` | `fin-01` | `finance` | ok | 96.8% | 100.0% (3/3) | — | — | — | 50.0% |
| `mineru` | `fin-02` | `finance` | ok | 88.7% | 100.0% (4/4) | 85.3% | — | — | 100.0% |
| `mineru` | `fin-03` | `finance` | ok | 69.4% | 100.0% (3/3) | — | — | — | 75.0% |
| `mineru` | `fin-04` | `finance` | ok | 87.6% | 75.0% (3/4) | — | — | — | 37.5% |
| `mineru` | `fin-05` | `finance` | ok | 84.6% | 100.0% (4/4) | 98.3% | — | — | 77.1% |
| `mineru` | `sci-01` | `science` | ok | 92.8% | 100.0% (4/4) | — | — | 93.8% | 56.2% |
| `mineru` | `sci-02` | `science` | ok | 98.0% | 100.0% (4/4) | 100.0% | — | 99.1% | 100.0% |
| `mineru` | `sci-03` | `science` | ok | 88.9% | 100.0% (4/4) | — | — | 100.0% | 50.0% |
| `mineru` | `sci-04` | `science` | ok | 82.8% | 66.7% (2/3) | — | — | 53.3% | 0.0% |
| `mineru` | `sci-05` | `science` | ok | 97.4% | 100.0% (3/3) | — | — | — | 100.0% |
| `mineru` | `sci-06` | `science` | ok | — | 100.0% (4/4) | — | — | — | 87.5% |
| `mineru` | `biz-01` | `business` | ok | 72.6% | 100.0% (4/4) | — | — | — | 75.0% |
| `mineru` | `biz-02` | `business` | ok | 80.4% | 75.0% (3/4) | — | — | — | 37.5% |
| `mineru` | `biz-03` | `business` | ok | 73.9% | 66.7% (2/3) | — | — | — | 87.5% |
| `mineru` | `biz-04` | `business` | ok | 62.2% | 100.0% (4/4) | — | — | — | 87.5% |
| `mineru` | `biz-05` | `business` | ok | — | 100.0% (4/4) | — | — | — | 87.5% |
| `mineru` | `diag-01` | `diagrams` | ok | — | 100.0% (4/4) | — | — | — | 37.5% |
| `mineru` | `diag-02` | `diagrams` | ok | — | 75.0% (3/4) | — | — | — | 25.0% |
| `mineru` | `diag-03` | `diagrams` | ok | 93.3% | 25.0% (1/4) | — | — | — | 37.5% |
| `mineru` | `diag-04` | `diagrams` | ok | 86.6% | 100.0% (3/3) | — | — | — | 50.0% |
| `mineru` | `diag-05` | `diagrams` | ok | 64.0% | 33.3% (1/3) | — | — | — | 83.3% |
| `mineru` | `pic-01` | `pictures` | ok | — | 0.0% (0/4) | — | — | — | 0.0% |
| `mineru` | `pic-02` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 37.5% |
| `mineru` | `pic-03` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 87.5% |
| `mineru` | `pic-04` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 62.5% |
| `mineru` | `pic-05` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 87.5% |
| `mineru` | `pic-06` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 37.5% |
| `mineru` | `pic-07` | `pictures` | ok | 45.2% | 33.3% (1/3) | — | — | — | 37.5% |
| `mineru` | `pic-08` | `pictures` | ok | 51.6% | 0.0% (0/3) | — | — | — | 91.7% |
| `mineru` | `pic-09` | `pictures` | ok | — | 50.0% (2/4) | — | — | — | 62.5% |
| `mineru` | `synth-math-150dpi` | `math` | ok | 79.1% | — | — | — | — | — |
| `mineru` | `synth-math-96dpi` | `math` | ok | 80.0% | — | — | — | — | — |
| `mineru` | `synth-fina-150dpi` | `finance` | ok | 89.9% | — | — | — | — | — |
| `mineru` | `synth-fina-96dpi` | `finance` | ok | 88.5% | — | — | — | — | — |
| `mineru` | `synth-scie-150dpi` | `science` | ok | 79.0% | — | — | — | — | — |
| `mineru` | `synth-scie-96dpi` | `science` | ok | 81.8% | — | — | — | — | — |
| `mineru` | `synth-busi-150dpi` | `business` | ok | 82.2% | — | — | — | — | — |
| `mineru` | `synth-busi-96dpi` | `business` | ok | 84.5% | — | — | — | — | — |
| `mineru` | `synth-diag-150dpi` | `diagrams` | ok | 71.2% | — | — | — | — | — |
| `mineru` | `synth-diag-96dpi` | `diagrams` | ok | 72.6% | — | — | — | — | — |
| `marker` | `math-01` | `math` | ok | 85.1% | 75.0% (3/4) | — | 16.7% | — | 75.0% |
| `marker` | `math-02` | `math` | ok | 86.9% | 60.0% (3/5) | — | 32.8% | — | 68.8% |
| `marker` | `math-03` | `math` | ok | 93.5% | 33.3% (1/3) | — | — | — | 37.5% |
| `marker` | `math-04` | `math` | ok | 89.2% | 100.0% (3/3) | — | — | — | 100.0% |
| `marker` | `math-05` | `math` | ok | 67.8% | 100.0% (4/4) | 100.0% | — | — | 72.9% |
| `marker` | `fin-01` | `finance` | ok | 95.3% | 100.0% (3/3) | — | — | — | 25.0% |
| `marker` | `fin-02` | `finance` | ok | 88.8% | 100.0% (4/4) | 93.0% | — | — | 92.5% |
| `marker` | `fin-03` | `finance` | ok | 69.4% | 100.0% (3/3) | — | — | — | 100.0% |
| `marker` | `fin-04` | `finance` | ok | 85.4% | 100.0% (4/4) | — | — | — | 100.0% |
| `marker` | `fin-05` | `finance` | ok | 91.8% | 50.0% (2/4) | 98.2% | — | — | 85.4% |
| `marker` | `sci-01` | `science` | ok | 92.8% | 100.0% (4/4) | — | — | 3.0% | 75.0% |
| `marker` | `sci-02` | `science` | ok | 95.6% | 100.0% (4/4) | 78.5% | — | 100.0% | 90.6% |
| `marker` | `sci-03` | `science` | ok | 91.3% | 75.0% (3/4) | — | — | 7.3% | 90.6% |
| `marker` | `sci-04` | `science` | ok | 92.6% | 100.0% (3/3) | — | — | 100.0% | 93.8% |
| `marker` | `sci-05` | `science` | ok | 99.6% | 100.0% (3/3) | — | — | — | 100.0% |
| `marker` | `sci-06` | `science` | ok | — | 100.0% (4/4) | — | — | — | 100.0% |
| `marker` | `biz-01` | `business` | ok | 64.6% | 100.0% (4/4) | — | — | — | 87.5% |
| `marker` | `biz-02` | `business` | ok | 76.8% | 100.0% (4/4) | — | — | — | 62.5% |
| `marker` | `biz-03` | `business` | ok | 76.3% | 66.7% (2/3) | — | — | — | 87.5% |
| `marker` | `biz-04` | `business` | ok | 59.1% | 100.0% (4/4) | — | — | — | 87.5% |
| `marker` | `biz-05` | `business` | ok | — | 100.0% (4/4) | — | — | — | 100.0% |
| `marker` | `diag-01` | `diagrams` | ok | — | 100.0% (4/4) | — | — | — | 50.0% |
| `marker` | `diag-02` | `diagrams` | ok | — | 100.0% (4/4) | — | — | — | 41.7% |
| `marker` | `diag-03` | `diagrams` | ok | 93.7% | 50.0% (2/4) | — | — | — | 87.5% |
| `marker` | `diag-04` | `diagrams` | ok | 91.1% | 33.3% (1/3) | — | — | — | 75.0% |
| `marker` | `diag-05` | `diagrams` | ok | 60.7% | 66.7% (2/3) | — | — | — | 50.0% |
| `marker` | `pic-01` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 37.5% |
| `marker` | `pic-02` | `pictures` | ok | — | 50.0% (2/4) | — | — | — | 25.0% |
| `marker` | `pic-03` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 100.0% |
| `marker` | `pic-04` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 33.3% |
| `marker` | `pic-05` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 87.5% |
| `marker` | `pic-06` | `pictures` | ok | — | 50.0% (2/4) | — | — | — | 25.0% |
| `marker` | `pic-07` | `pictures` | ok | 58.9% | 33.3% (1/3) | — | — | — | 50.0% |
| `marker` | `pic-08` | `pictures` | ok | 51.1% | 0.0% (0/3) | — | — | — | 91.7% |
| `marker` | `pic-09` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 50.0% |
| `marker` | `synth-math-150dpi` | `math` | ok | 81.2% | — | — | — | — | — |
| `marker` | `synth-math-96dpi` | `math` | ok | 81.5% | — | — | — | — | — |
| `marker` | `synth-fina-150dpi` | `finance` | ok | 93.3% | — | — | — | — | — |
| `marker` | `synth-fina-96dpi` | `finance` | ok | 93.3% | — | — | — | — | — |
| `marker` | `synth-scie-150dpi` | `science` | ok | 93.9% | — | — | — | — | — |
| `marker` | `synth-scie-96dpi` | `science` | ok | 93.8% | — | — | — | — | — |
| `marker` | `synth-busi-150dpi` | `business` | ok | 88.0% | — | — | — | — | — |
| `marker` | `synth-busi-96dpi` | `business` | ok | 87.9% | — | — | — | — | — |
| `marker` | `synth-diag-150dpi` | `diagrams` | ok | 66.1% | — | — | — | — | — |
| `marker` | `synth-diag-96dpi` | `diagrams` | ok | 64.5% | — | — | — | — | — |
| `deepseek-ocr` | `math-01` | `math` | ok | 78.5% | 100.0% (4/4) | — | 100.0% | — | 100.0% |
| `deepseek-ocr` | `math-02` | `math` | ok | 82.9% | 100.0% (5/5) | — | 96.9% | — | 100.0% |
| `deepseek-ocr` | `math-03` | `math` | ok | 85.7% | 33.3% (1/3) | — | — | — | 100.0% |
| `deepseek-ocr` | `math-04` | `math` | ok | 80.0% | 100.0% (3/3) | — | — | — | 91.7% |
| `deepseek-ocr` | `math-05` | `math` | ok | 60.7% | 100.0% (4/4) | 0.0% | — | — | 77.1% |
| `deepseek-ocr` | `fin-01` | `finance` | ok | 90.2% | 100.0% (3/3) | — | — | — | 50.0% |
| `deepseek-ocr` | `fin-02` | `finance` | ok | 83.2% | 100.0% (4/4) | 0.0% | — | — | 100.0% |
| `deepseek-ocr` | `fin-03` | `finance` | ok | 58.7% | 100.0% (3/3) | — | — | — | 100.0% |
| `deepseek-ocr` | `fin-04` | `finance` | ok | 79.7% | 100.0% (4/4) | — | — | — | 87.5% |
| `deepseek-ocr` | `fin-05` | `finance` | ok | 86.9% | 100.0% (4/4) | 0.0% | — | — | 100.0% |
| `deepseek-ocr` | `sci-01` | `science` | ok | 89.9% | 100.0% (4/4) | — | — | 3.0% | 87.5% |
| `deepseek-ocr` | `sci-02` | `science` | ok | 91.0% | 100.0% (4/4) | 0.0% | — | 53.8% | 96.9% |
| `deepseek-ocr` | `sci-03` | `science` | ok | 87.9% | 100.0% (4/4) | — | — | 77.4% | 97.5% |
| `deepseek-ocr` | `sci-04` | `science` | ok | 82.8% | 66.7% (2/3) | — | — | 53.3% | 90.0% |
| `deepseek-ocr` | `sci-05` | `science` | ok | 94.4% | 100.0% (3/3) | — | — | — | 100.0% |
| `deepseek-ocr` | `sci-06` | `science` | ok | — | 100.0% (4/4) | — | — | — | 87.5% |
| `deepseek-ocr` | `biz-01` | `business` | ok | 62.9% | 100.0% (4/4) | — | — | — | 91.7% |
| `deepseek-ocr` | `biz-02` | `business` | ok | 64.9% | 100.0% (4/4) | — | — | — | 75.0% |
| `deepseek-ocr` | `biz-03` | `business` | ok | 71.3% | 66.7% (2/3) | — | — | — | 87.5% |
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
| `deepseek-ocr` | `pic-07` | `pictures` | ok | 29.3% | 0.0% (0/3) | — | — | — | 12.5% |
| `deepseek-ocr` | `pic-08` | `pictures` | ok | 45.1% | 0.0% (0/3) | — | — | — | 100.0% |
| `deepseek-ocr` | `pic-09` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 62.5% |
| `deepseek-ocr` | `synth-math-150dpi` | `math` | ok | 76.3% | — | — | — | — | — |
| `deepseek-ocr` | `synth-math-96dpi` | `math` | ok | 78.3% | — | — | — | — | — |
| `deepseek-ocr` | `synth-fina-150dpi` | `finance` | ok | 86.0% | — | — | — | — | — |
| `deepseek-ocr` | `synth-fina-96dpi` | `finance` | ok | 86.5% | — | — | — | — | — |
| `deepseek-ocr` | `synth-scie-150dpi` | `science` | ok | 89.1% | — | — | — | — | — |
| `deepseek-ocr` | `synth-scie-96dpi` | `science` | ok | 90.3% | — | — | — | — | — |
| `deepseek-ocr` | `synth-busi-150dpi` | `business` | ok | 86.2% | — | — | — | — | — |
| `deepseek-ocr` | `synth-busi-96dpi` | `business` | ok | 86.2% | — | — | — | — | — |
| `deepseek-ocr` | `synth-diag-150dpi` | `diagrams` | ok | 45.9% | — | — | — | — | — |
| `deepseek-ocr` | `synth-diag-96dpi` | `diagrams` | ok | 45.6% | — | — | — | — | — |
| `pymupdf4llm` | `math-01` | `math` | ok | 92.9% | 75.0% (3/4) | — | 0.0% | — | 74.0% |
| `pymupdf4llm` | `math-02` | `math` | ok | 86.8% | 60.0% (3/5) | — | 0.0% | — | 66.7% |
| `pymupdf4llm` | `math-03` | `math` | ok | 93.7% | 100.0% (3/3) | — | — | — | 91.7% |
| `pymupdf4llm` | `math-04` | `math` | ok | 91.5% | 100.0% (3/3) | — | — | — | 87.5% |
| `pymupdf4llm` | `math-05` | `math` | ok | 69.5% | 100.0% (4/4) | 98.0% | — | — | 100.0% |
| `pymupdf4llm` | `fin-01` | `finance` | ok | 97.6% | 100.0% (3/3) | — | — | — | 100.0% |
| `pymupdf4llm` | `fin-02` | `finance` | ok | 91.5% | 100.0% (4/4) | 92.1% | — | — | 77.5% |
| `pymupdf4llm` | `fin-03` | `finance` | ok | 70.5% | 100.0% (3/3) | — | — | — | 100.0% |
| `pymupdf4llm` | `fin-04` | `finance` | ok | 85.6% | 75.0% (3/4) | — | — | — | 100.0% |
| `pymupdf4llm` | `fin-05` | `finance` | ok | 92.1% | 100.0% (4/4) | 99.5% | — | — | 89.6% |
| `pymupdf4llm` | `sci-01` | `science` | ok | 87.9% | 75.0% (3/4) | — | — | — | 87.5% |
| `pymupdf4llm` | `sci-02` | `science` | ok | 96.5% | 100.0% (4/4) | 96.9% | — | — | 100.0% |
| `pymupdf4llm` | `sci-03` | `science` | ok | 92.8% | 100.0% (4/4) | — | — | — | 97.5% |
| `pymupdf4llm` | `sci-04` | `science` | ok | 93.1% | 100.0% (3/3) | — | — | — | 81.2% |
| `pymupdf4llm` | `sci-05` | `science` | ok | 99.5% | 100.0% (3/3) | — | — | — | 100.0% |
| `pymupdf4llm` | `sci-06` | `science` | ok | — | 100.0% (4/4) | — | — | — | 100.0% |
| `pymupdf4llm` | `biz-01` | `business` | ok | 72.4% | 75.0% (3/4) | — | — | — | 100.0% |
| `pymupdf4llm` | `biz-02` | `business` | ok | 66.0% | 75.0% (3/4) | — | — | — | 62.5% |
| `pymupdf4llm` | `biz-03` | `business` | ok | 80.7% | 100.0% (3/3) | — | — | — | 100.0% |
| `pymupdf4llm` | `biz-04` | `business` | ok | 62.6% | 75.0% (3/4) | — | — | — | 75.0% |
| `pymupdf4llm` | `biz-05` | `business` | ok | — | 0.0% (0/4) | — | — | — | 0.0% |
| `pymupdf4llm` | `diag-01` | `diagrams` | ok | — | 50.0% (2/4) | — | — | — | 25.0% |
| `pymupdf4llm` | `diag-02` | `diagrams` | ok | — | 0.0% (0/4) | — | — | — | 16.7% |
| `pymupdf4llm` | `diag-03` | `diagrams` | ok | 93.0% | 100.0% (4/4) | — | — | — | 100.0% |
| `pymupdf4llm` | `diag-04` | `diagrams` | ok | 92.0% | 100.0% (3/3) | — | — | — | 75.0% |
| `pymupdf4llm` | `diag-05` | `diagrams` | ok | 61.9% | 100.0% (3/3) | — | — | — | 75.0% |
| `pymupdf4llm` | `pic-01` | `pictures` | ok | — | 0.0% (0/4) | — | — | — | 12.5% |
| `pymupdf4llm` | `pic-02` | `pictures` | ok | — | 50.0% (2/4) | — | — | — | 12.5% |
| `pymupdf4llm` | `pic-03` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 0.0% |
| `pymupdf4llm` | `pic-04` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 25.0% |
| `pymupdf4llm` | `pic-05` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 100.0% |
| `pymupdf4llm` | `pic-06` | `pictures` | ok | — | 50.0% (2/4) | — | — | — | 37.5% |
| `pymupdf4llm` | `pic-07` | `pictures` | ok | 58.7% | 100.0% (3/3) | — | — | — | 58.3% |
| `pymupdf4llm` | `pic-08` | `pictures` | ok | 53.0% | 33.3% (1/3) | — | — | — | 50.0% |
| `pymupdf4llm` | `pic-09` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 37.5% |
| `pymupdf4llm` | `synth-math-150dpi` | `math` | ok | 72.6% | — | — | — | — | — |
| `pymupdf4llm` | `synth-math-96dpi` | `math` | ok | 83.1% | — | — | — | — | — |
| `pymupdf4llm` | `synth-fina-150dpi` | `finance` | ok | 93.8% | — | — | — | — | — |
| `pymupdf4llm` | `synth-fina-96dpi` | `finance` | ok | 93.1% | — | — | — | — | — |
| `pymupdf4llm` | `synth-scie-150dpi` | `science` | ok | 57.6% | — | — | — | — | — |
| `pymupdf4llm` | `synth-scie-96dpi` | `science` | ok | 58.6% | — | — | — | — | — |
| `pymupdf4llm` | `synth-busi-150dpi` | `business` | ok | 69.6% | — | — | — | — | — |
| `pymupdf4llm` | `synth-busi-96dpi` | `business` | ok | 69.7% | — | — | — | — | — |
| `pymupdf4llm` | `synth-diag-150dpi` | `diagrams` | ok | 38.2% | — | — | — | — | — |
| `pymupdf4llm` | `synth-diag-96dpi` | `diagrams` | ok | 38.6% | — | — | — | — | — |
| `docling` | `math-01` | `math` | ok | 88.3% | 75.0% (3/4) | — | 0.0% | — | 86.5% |
| `docling` | `math-02` | `math` | ok | 87.2% | 60.0% (3/5) | — | 0.0% | — | 58.3% |
| `docling` | `math-03` | `math` | ok | 93.2% | 33.3% (1/3) | — | — | — | 58.3% |
| `docling` | `math-04` | `math` | ok | 89.1% | 100.0% (3/3) | — | — | — | 87.5% |
| `docling` | `math-05` | `math` | ok | 68.0% | 100.0% (4/4) | 100.0% | — | — | 68.8% |
| `docling` | `fin-01` | `finance` | ok | 96.3% | 100.0% (3/3) | — | — | — | 50.0% |
| `docling` | `fin-02` | `finance` | ok | 88.7% | 100.0% (4/4) | 31.2% | — | — | 56.7% |
| `docling` | `fin-03` | `finance` | ok | 67.8% | 100.0% (3/3) | — | — | — | 100.0% |
| `docling` | `fin-04` | `finance` | ok | 87.8% | 100.0% (4/4) | — | — | — | 100.0% |
| `docling` | `fin-05` | `finance` | ok | 93.5% | 50.0% (2/4) | 100.0% | — | — | 46.9% |
| `docling` | `sci-01` | `science` | ok | 94.1% | 100.0% (4/4) | — | — | 4.8% | 43.8% |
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
| `docling` | `pic-05` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 75.0% |
| `docling` | `pic-06` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 62.5% |
| `docling` | `pic-07` | `pictures` | ok | 32.6% | 0.0% (0/3) | — | — | — | 37.5% |
| `docling` | `pic-08` | `pictures` | ok | 50.0% | 33.3% (1/3) | — | — | — | 33.3% |
| `docling` | `pic-09` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 62.5% |
| `docling` | `synth-math-150dpi` | `math` | ok | 81.9% | — | — | — | — | — |
| `docling` | `synth-math-96dpi` | `math` | ok | 71.1% | — | — | — | — | — |
| `docling` | `synth-fina-150dpi` | `finance` | ok | 81.7% | — | — | — | — | — |
| `docling` | `synth-fina-96dpi` | `finance` | ok | 88.8% | — | — | — | — | — |
| `docling` | `synth-scie-150dpi` | `science` | ok | 80.7% | — | — | — | — | — |
| `docling` | `synth-scie-96dpi` | `science` | ok | 78.4% | — | — | — | — | — |
| `docling` | `synth-busi-150dpi` | `business` | ok | 87.7% | — | — | — | — | — |
| `docling` | `synth-busi-96dpi` | `business` | ok | 87.7% | — | — | — | — | — |
| `docling` | `synth-diag-150dpi` | `diagrams` | ok | 55.2% | — | — | — | — | — |
| `docling` | `synth-diag-96dpi` | `diagrams` | ok | 53.6% | — | — | — | — | — |
| `paddleocr` | `math-01` | `math` | ok | 78.7% | 100.0% (4/4) | — | 100.0% | — | 81.2% |
| `paddleocr` | `math-02` | `math` | ok | 62.7% | 40.0% (2/5) | — | 96.9% | — | 44.5% |
| `paddleocr` | `math-03` | `math` | ok | 90.9% | 33.3% (1/3) | — | — | — | 100.0% |
| `paddleocr` | `math-04` | `math` | ok | 81.2% | 33.3% (1/3) | — | — | — | 37.5% |
| `paddleocr` | `math-05` | `math` | ok | 62.4% | 100.0% (4/4) | 38.9% | — | — | 77.1% |
| `paddleocr` | `fin-01` | `finance` | ok | 94.1% | 100.0% (3/3) | — | — | — | 62.5% |
| `paddleocr` | `fin-02` | `finance` | ok | 82.5% | 50.0% (2/4) | 82.6% | — | — | 76.7% |
| `paddleocr` | `fin-03` | `finance` | ok | 58.9% | 33.3% (1/3) | — | — | — | 62.5% |
| `paddleocr` | `fin-04` | `finance` | ok | 57.6% | 25.0% (1/4) | — | — | — | 12.5% |
| `paddleocr` | `fin-05` | `finance` | ok | 70.8% | 75.0% (3/4) | 92.4% | — | — | 61.3% |
| `paddleocr` | `sci-01` | `science` | ok | 89.0% | 100.0% (4/4) | — | — | 64.3% | 75.0% |
| `paddleocr` | `sci-02` | `science` | ok | 93.9% | 100.0% (4/4) | 71.4% | — | 69.7% | 90.6% |
| `paddleocr` | `sci-03` | `science` | ok | 85.8% | 100.0% (4/4) | — | — | 66.3% | 65.6% |
| `paddleocr` | `sci-04` | `science` | ok | 80.2% | 100.0% (3/3) | — | — | 100.0% | 50.0% |
| `paddleocr` | `sci-05` | `science` | ok | 96.9% | 100.0% (3/3) | — | — | — | 75.0% |
| `paddleocr` | `sci-06` | `science` | ok | — | 0.0% (0/4) | — | — | — | 0.0% |
| `paddleocr` | `biz-01` | `business` | ok | 61.1% | 100.0% (4/4) | — | — | — | 37.5% |
| `paddleocr` | `biz-02` | `business` | ok | 66.6% | 100.0% (4/4) | — | — | — | 50.0% |
| `paddleocr` | `biz-03` | `business` | ok | 68.2% | 33.3% (1/3) | — | — | — | 37.5% |
| `paddleocr` | `biz-04` | `business` | ok | 47.0% | 50.0% (2/4) | — | — | — | 12.5% |
| `paddleocr` | `biz-05` | `business` | ok | — | 75.0% (3/4) | — | — | — | 37.5% |
| `paddleocr` | `diag-01` | `diagrams` | ok | — | 25.0% (1/4) | — | — | — | 25.0% |
| `paddleocr` | `diag-02` | `diagrams` | ok | — | 25.0% (1/4) | — | — | — | 0.0% |
| `paddleocr` | `diag-03` | `diagrams` | ok | 90.1% | 50.0% (2/4) | — | — | — | 75.0% |
| `paddleocr` | `diag-04` | `diagrams` | ok | 91.2% | 33.3% (1/3) | — | — | — | 37.5% |
| `paddleocr` | `diag-05` | `diagrams` | ok | 56.0% | 33.3% (1/3) | — | — | — | 25.0% |
| `paddleocr` | `pic-01` | `pictures` | ok | — | 75.0% (3/4) | — | — | — | 0.0% |
| `paddleocr` | `pic-02` | `pictures` | ok | — | 50.0% (2/4) | — | — | — | 50.0% |
| `paddleocr` | `pic-03` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 62.5% |
| `paddleocr` | `pic-04` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 50.0% |
| `paddleocr` | `pic-05` | `pictures` | ok | — | 100.0% (4/4) | — | — | — | 87.5% |
| `paddleocr` | `pic-06` | `pictures` | fail/empty | — | 0.0% (0/4) | — | — | — | 0.0% |
| `paddleocr` | `pic-07` | `pictures` | ok | 57.2% | 0.0% (0/3) | — | — | — | 33.3% |
| `paddleocr` | `pic-08` | `pictures` | fail/empty | 0.0% | 0.0% (0/3) | — | — | — | 0.0% |
| `paddleocr` | `pic-09` | `pictures` | ok | — | 50.0% (2/4) | — | — | — | 37.5% |
| `paddleocr` | `synth-math-150dpi` | `math` | ok | 71.7% | — | — | — | — | — |
| `paddleocr` | `synth-math-96dpi` | `math` | ok | 68.8% | — | — | — | — | — |
| `paddleocr` | `synth-fina-150dpi` | `finance` | ok | 82.7% | — | — | — | — | — |
| `paddleocr` | `synth-fina-96dpi` | `finance` | ok | 78.7% | — | — | — | — | — |
| `paddleocr` | `synth-scie-150dpi` | `science` | ok | 81.2% | — | — | — | — | — |
| `paddleocr` | `synth-scie-96dpi` | `science` | ok | 76.4% | — | — | — | — | — |
| `paddleocr` | `synth-busi-150dpi` | `business` | ok | 80.9% | — | — | — | — | — |
| `paddleocr` | `synth-busi-96dpi` | `business` | ok | 82.8% | — | — | — | — | — |
| `paddleocr` | `synth-diag-150dpi` | `diagrams` | ok | 61.5% | — | — | — | — | — |
| `paddleocr` | `synth-diag-96dpi` | `diagrams` | ok | 62.2% | — | — | — | — | — |

## 8. RTX 5090 (32 GB) vs Apple M4 (24 GB unified)

This section is written by hand. `report` does not generate it, so re-rendering the sheet drops it. RTX 5090 figures come from [`results/combined/leaderboard.json`](../combined/leaderboard.json) and [`results/combined/SCORESHEET.md`](../combined/SCORESHEET.md) (`rtx-5090-32gb`, run `p4-full`). Apple M4 figures come from the tables above (`apple-m4-24gb`). The corpus and checks are the same (45 documents, 423 pages), and so are the weights.

**Where the judge ran.** Conversion ran on the M4. The VLM judge (`gemma4:26b`, temperature 0, seed 42) ran on the RTX 5090 box's Ollama, reached over the network. It is the same model and settings as `p4-full`, where the judge ran on that same box. Judge scores are therefore comparable between targets. Judge time is not in any speed figure. `scores.json` records this as `judge.endpoint: "remote-ollama"`.

**Seven of eight engines ran on the M4.** Docling, Granite-Docling, Marker, MinerU, PaddleOCR, PyMuPDF4LLM, and DeepSeek-OCR are scored above. **GROBID was not run** on the Mac (no Java runtime, no Docker, no GROBID service on :8070). Its `rtx-5090-32gb` reference score is **67.7%**. See [`BLOCKERS.md`](./BLOCKERS.md) for PaddleOCR's setup dependency (`paddleocr[doc-parser]` → `paddlex[ocr]`) and the chain's historical false positives.

### Overall, speed, memory, failures

| Engine | Overall 5090 | Overall M4 | Warm s/p 5090 | Warm s/p M4 | M4 / 5090 speed | Total Wall 5090 | Total Wall M4 | Peak VRAM Δ 5090 | Peak RSS Δ M4 | Fail/Empty 5090 | Fail/Empty M4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Granite-Docling V2 2B | 83.5 | **87.5** | 9.42 | 22.81 | 2.4× slower | 1h 31m | 2h 42m | +29455 MB | +5499 MB | 6.7% | 0.0% |
| MinerU 2.5 | **83.0** | 81.5 | — | — | — | 20m 25s | 11m 47s | +11170 MB | +5482 MB | 0.0% | 0.0% |
| Marker (Surya) | 80.2 | 78.7 | 0.66 | **0.26** | **2.5× faster** | 5m 24s | 1m 46s | +2 MB | +2459 MB | 0.0% | 0.0% |
| DeepSeek-OCR (Ollama) | 76.7 | 76.8 | 1.54 | 13.28 | 8.6× slower | 11m 34s | 1h 35m | +16844 MB | +3159 MB ¹ | 0.0% | 0.0% |
| PaddleOCR PP-StructureV3 | 70.8 | 69.2 | 1.16 | 26.63 | 23× slower | 10m 44s | 7h 26m | +29965 MB | +18608 MB | 0.0% | **4.4%** ² |
| Docling Standard | 70.7 | 70.5 | 0.57 | 2.57 | 4.5× slower | 3m 39s | 11m 25s | +10925 MB | +6214 MB | 0.0% | 0.0% |
| PyMuPDF4LLM | 48.9 | **71.7** ³ | 0.57 | **0.39** | 1.5× faster | 4m 24s | 3m 0s | +7059 MB ⁴ | +2336 MB | 44.4% | 0.0% |
| GROBID (references only) | — | not run | 0.12 | — | — | 11s | — | +1 MB | — | 33.3% of 6 | not run |

Warm speed ratios use median warm seconds per page where both targets have a value. MinerU reloads models per document on both targets, so no warm median is reported. **Total Wall** is end-to-end engine time for all 45 documents (failures and timeouts included); see `docs/METHODOLOGY.md` §6.

**Memory is not comparable 1:1.** The 5090 column is a CUDA VRAM delta over the idle card. The M4 column is the peak resident memory (RSS) of the runner's process tree on unified memory, plus the Ollama server's growth for DeepSeek-OCR. RSS can miss driver-held Metal buffers (`docs/METHODOLOGY.md` §4.8).

1. **The DeepSeek-OCR M4 figure excludes the model weights.** The warmup pass had already loaded the model into Ollama before the timed run took its baseline, so the delta is working growth only. Ollama lists `deepseek-ocr:latest` at about 6.7 GB. Budget about 6.7 GB resident plus up to about 3 GB of growth. The 5090's +16844 MB includes the model load.
2. **PaddleOCR on the M4** returned fail/empty on **`pic-06`** and **`pic-08`** (4.4% corpus-wide). It runs on CPU (`paddleocr-ppstructurev3-cpu`), with a warm median of **26.63 s/p** and a peak RSS of **+18608 MB** — far heavier than the 5090 CUDA run (+29965 MB VRAM but **1.16 s/p** warm).
3. **The PyMuPDF4LLM M4 score is not the same baseline as the 5090's.** PyMuPDF4LLM 2.2 defaults to `use_ocr=True` and calls Tesseract when it finds one. The M4 has Tesseract installed. The 5090 run evidently did not (synthetic similarity 0%, 20 of 45 documents empty). On the M4 it OCR'd the image-only pages: synthetic similarity 67.5% and no empty output. The 22.8-point overall gain (48.9 to 71.7) comes from Tesseract, not from the hardware. The same pymupdf4llm version (2.2) ran on both.
4. PyMuPDF4LLM does not use the GPU. Its 5090 VRAM delta is other activity on the card, not the engine.

**Granite-Docling quality flipped with the backend.** M4 uses MLX (`docling-vlm-mlx`, **87.5** overall, 0% fail/empty). The 5090 CUDA/transformers run scored **83.5** with **6.7%** fail/empty (three image cheat sheets: timeouts and `VlmPipeline` crashes).

### Specialty winners

| Specialty | Winner `rtx-5090-32gb` | Winner `apple-m4-24gb` |
|---|---|---|
| `math` | Granite-Docling (90.8) | Granite-Docling (90.8) |
| `finance` | Granite-Docling (92.7) | **PyMuPDF4LLM (93.9)** |
| `science` | MinerU 2.5 (87.2) | **MinerU 2.5 (88.6)** |
| `business` | Granite-Docling (89.5) | Granite-Docling (89.5) |
| `diagrams` | Granite-Docling (81.1) | Granite-Docling (81.3) |
| `pictures` | MinerU 2.5 (68.8) | **Granite-Docling (75.5)** |

Per-engine specialty scores (0–100) on both targets:

| Specialty | Granite 5090 / M4 | MinerU 5090 / M4 | Marker 5090 / M4 | DeepSeek 5090 / M4 | PyMuPDF 5090 / M4 | Docling 5090 / M4 | Paddle 5090 / M4 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `math` | 90.8 / 90.8 | 87.0 / 86.5 | 70.9 / 66.7 | 83.5 / 83.5 | 50.7 / 64.3 | 60.5 / 60.0 | 74.7 / 74.8 |
| `finance` | 92.7 / 92.7 | 90.8 / 89.6 | 90.3 / 90.8 | 67.8 / 67.8 | 76.5 / **93.9** | 80.8 / 80.8 | 72.5 / 72.4 |
| `science` | 81.0 / 80.9 | **87.2** / **88.6** | 86.0 / 86.1 | 78.6 / 78.6 | 64.3 / 87.4 | 77.6 / 77.1 | 79.5 / 79.2 |
| `business` | 89.5 / 89.5 | 84.1 / 83.9 | 87.8 / 87.8 | 87.6 / 87.3 | 51.1 / 68.6 | 77.2 / 77.2 | 70.3 / 70.3 |
| `diagrams` | 81.1 / 81.3 | 67.4 / 66.6 | 74.9 / 71.0 | 66.3 / 66.6 | 47.4 / 63.3 | 58.7 / 58.7 | 48.1 / 47.6 |
| `pictures` | 47.8 / **75.5** | **68.8** / 60.1 | 65.2 / 65.5 | 66.3 / 66.3 | 19.8 / 56.0 | 62.3 / 62.3 | 58.7 / 46.9 |

PyMuPDF4LLM's M4 finance and science figures depend on Tesseract (note 3). Granite's M4 `pictures` win uses MLX without the 5090 cheat-sheet failures.

### Scholarly reference extraction (`science` docs, 4 scored)

| Engine | Ref score `rtx-5090-32gb` | Ref score `apple-m4-24gb` |
|---|---:|---:|
| MinerU 2.5 | **86.6%** | **86.6%** |
| PaddleOCR PP-StructureV3 | 74.5% | 75.1% |
| GROBID (refs only) | **67.7%** | not run |
| Marker (Surya) | 52.6% | 52.6% |
| Docling Standard | 47.0% | 47.0% |
| DeepSeek-OCR (Ollama) | 46.9% | 46.9% |
| Granite-Docling V2 2B | 42.0% | 42.0% |
| PyMuPDF4LLM | — | — |

MinerU ties across hardware for references. GROBID remains the only refs-only engine measured on the 5090; it was not attempted on the M4.

### Failures

- **M4:** six engines finished 45/45 with 0% fail/empty. **PaddleOCR** failed empty on **2/45** documents (`pic-06`, `pic-08`). **GROBID** was not run. The chain's run checker falsely flagged `pymupdf4llm` and `deepseek-ocr` as blocked twice each; see `BLOCKERS.md`.
- **5090:** Granite-Docling lost 3 image cheat sheets (2× 900 s cap, 1× `VlmPipeline` crash). PyMuPDF4LLM returned empty on 20 image-only documents. GROBID failed 2 of 6 science docs. PaddleOCR completed 45/45 with 0% fail/empty.

### Recommendation: what to run on the Mac, what to send to the 5090

The second-brain app shares the Mac's 24 GB, so the local choice is about footprint as much as score.

- **Best M4 quality (when latency is acceptable): Granite-Docling V2 2B MLX** — **87.5** overall, leads **four of six** specialties (`math`, `business`, `diagrams`, `pictures`; PyMuPDF4LLM wins `finance`, MinerU wins `science`), **75.5** on `pictures`, **0%** fail/empty, about **22.8 s/p** warm, **2h 42m** total wall, and **+5499 MB** RSS. Use for high-stakes layout, math, and cheat sheets when you can wait.
- **Default fast path on the Mac: Marker (Surya) MPS** — **78.7** overall at **0.26 s/p** warm (**1m 46s** total wall) with **+2459 MB** RSS. Best balance of speed and quality among GPU engines here; weak on math checks (58.6% struct/math).
- **Finance-first local pass: PyMuPDF4LLM + Tesseract** — **93.9** on `finance`, **0.39 s/p** warm, **3m 0s** total wall, **+2336 MB** RSS, **0%** empty on this run. Treat as first pass only (math struct 48.3%, pictures 56.0); scores are not comparable with the 5090 run without matching `use_ocr` / Tesseract.
- **Science / references on the Mac: MinerU 2.5** — **81.5** overall, **88.6** `science`, **86.6%** ref score (matches 5090). No warm median (per-doc reloads); **11m 47s** total wall; budget **+5482 MB** RSS.
- **DeepSeek-OCR locally** for a trickle of scanned or math-heavy pages — same **76.8** quality as the 5090, **13.28 s/p** warm (**8.6×** slower than 1.54 s/p there), **1h 35m** total wall, **+3159 MB** RSS growth on top of ~6.7 GB in Ollama.
- **Avoid PaddleOCR as a default on the Mac** unless you need its math struct score — **69.2** overall, **26.63 s/p**, **7h 26m** total wall, **+18608 MB** RSS, **4.4%** fail/empty on pictures; the 5090 CUDA build is **23×** faster warm for similar overall score.
- **Offload to `rtx-5090-32gb` for:** large DeepSeek-OCR backlogs (~**2,300** pages/hour warm vs ~**270** on the M4); **GROBID** reference extraction (**67.7%**, not available on the M4 in this run); **PaddleOCR** throughput at **1.16 s/p**; and PyMuPDF4LLM baselines **without** Tesseract when you need apples-to-apples against **48.9** overall.