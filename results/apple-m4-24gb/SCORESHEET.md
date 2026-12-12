# ocr-bench Report — `apple-m4-24gb`

- **Timestamp (UTC):** 2026-12-12T01:07:13.987310+00:00
- **Hardware:** Apple M4, 24 GB unified memory, macOS 27.2.1
- **Offline conversion mode:** `True` (`HF_DATASETS_OFFLINE=1`, `HF_HUB_OFFLINE=1`, `MINERU_MODEL_SOURCE=local`, `OCR_BENCH_OFFLINE=1`, `PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True`, `TRANSFORMERS_OFFLINE=1`)
- **Methodology:** See `docs/METHODOLOGY.md` (weights renormalized automatically over active metrics).
- **Regenerate:** `ocr-bench report --run results/apple-m4-24gb --out results/apple-m4-24gb/SCORESHEET.md` (reads only `scores.json`).

## 1. Overall Weighted Leaderboard

| Rank | Engine | Overall (0–100) | Checks% | Synth OCR% | Text Sim% | Struct/Math% | VLM Judge% | Fail/Empty% | Warm s/p | Peak Mem Δ |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **DeepSeek-OCR (Ollama)** (`deepseek-ocr`) | **76.8** | 83.9% | 77.0% | 74.6% | 49.2% | 84.4% | 0.0% | 13.28s | +3159 MB (RSS) |
| 2 | **PyMuPDF4LLM (CPU baseline)** (`pymupdf4llm`) | **71.7** | 76.1% | 67.5% | 82.6% | 48.3% | 69.0% | 0.0% | 0.39s | +2336 MB (RSS) |

> **Memory:** `(RSS)` is the runner process tree's peak resident memory on unified memory (plus the Ollama server's growth for Ollama engines). It is not comparable 1:1 with a CUDA VRAM delta. See `docs/METHODOLOGY.md`.

> **Omitted from ranked table (0 docs attempted):** `docling` (SKIPPED: venv 'docling' not found under venvs dir), `granite-docling` (SKIPPED: venv 'docling' not found under venvs dir), `marker` (SKIPPED: venv 'marker' not found under venvs dir), `mineru` (SKIPPED: venv 'mineru' not found under venvs dir), `paddleocr` (SKIPPED: venv 'paddleocr' not found under venvs dir)

## 2. Per-Specialty Winner Matrix

`pictures` is the image cheat-sheet set (visual cheat sheets, field cards, and other image-only layouts). GROBID is omitted here and scored only under scholarly references.

| Specialty | Winner | `deepseek-ocr` | `pymupdf4llm` |
|---|---|---:|---:|
| `math` | **deepseek-ocr** (83.5) | 83.5 | 64.3 |
| `finance` | **pymupdf4llm** (93.9) | 67.8 | 93.9 |
| `science` | **pymupdf4llm** (87.4) | 78.6 | 87.4 |
| `business` | **deepseek-ocr** (87.3) | 87.3 | 68.6 |
| `diagrams` | **deepseek-ocr** (66.6) | 66.6 | 63.3 |
| `pictures` | **deepseek-ocr** (66.3) | 66.3 | 56.0 |

## 3. Speed & Peak Memory

| Engine | Backend | Docs | Pages | Cold Wall | Cold s/p | Warm Med s/p | Warm Mean s/p | Peak Mem Δ | Peak Raw VRAM |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| DeepSeek-OCR (Ollama) | `ollama:deepseek-ocr:latest` | 45 | 423 | 172.99s | 11.53s | 13.28s | 15.94s | +3159 MB (RSS) | — |
| PyMuPDF4LLM (CPU baseline) | `pymupdf4llm-cpu` | 45 | 423 | 2.33s | 0.16s | 0.39s | 0.56s | +2336 MB (RSS) | — |

## 4. Synthetic Stress Set (Image-Only, 1.5° Skew + Noise/JPEG)

| Engine | 150 DPI Sim% | 150 DPI CER% | 96 DPI Sim% | 96 DPI CER% | Degradation Δ (96−150) |
|---|---:|---:|---:|---:|---:|
| PyMuPDF4LLM (CPU baseline) | 66.4% | 36.6% | 68.6% | 32.4% | +2.3 pts |
| DeepSeek-OCR (Ollama) | 76.7% | 28.1% | 77.4% | 28.9% | +0.7 pts |

## 5. Scholarly Reference Extraction (`science` docs)

| Engine | Scope | Docs | Ref Score% | Count Recall% | Anchor Fidelity% |
|---|---|---:|---:|---:|---:|
| DeepSeek-OCR (Ollama) | full-doc | 4 | 46.9% | 58.1% | 42.1% |

## 6. Unit-Test Check Pass Rate by Type (olmOCR-Bench Style)

| Engine | Overall Checks% | Present% | Absent% | Order% | Table Cell% | Math% |
|---|---:|---:|---:|---:|---:|---:|
| DeepSeek-OCR (Ollama) | 83.9% | 85.2% | 100.0% | 74.3% | 100.0% | 100.0% |
| PyMuPDF4LLM (CPU baseline) | 76.1% | 82.7% | 16.7% | 74.3% | 100.0% | 0.0% |

## 7. Per-Document Diagnostic Breakdown

| Engine | Doc | Specialty | Status | Text Sim% | Checks% | TEDS-lite% | Math% | Ref% | VLM Judge% |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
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

## 8. RTX 5090 (32 GB) vs Apple M4 (24 GB unified)

This section is written by hand. `report` does not generate it, so re-rendering the sheet drops it. RTX 5090 figures come from [`results/p4-full/SCORESHEET.md`](../p4-full/SCORESHEET.md) (Windows 11, `rtx-5090-32gb`). Apple M4 figures come from the tables above (`apple-m4-24gb`). The corpus and checks are the same (45 documents, 423 pages), and so are the weights.

**Where the judge ran.** Conversion ran on the M4. The VLM judge (`gemma4:26b`, temperature 0, seed 42) ran on the RTX 5090 box's Ollama, reached over the network. It is the same model and settings as `p4-full`, where the judge ran on that same box. Judge scores are therefore comparable between targets. Judge time is not in any speed figure. `scores.json` records this as `judge.endpoint: "remote-ollama"`.

**Only two of eight engines ran on the M4.** The chain built only the default `core` and `pymupdf4llm` venvs (`setup_venvs.sh` was called without `--engines`). Docling, Granite-Docling, Marker, MinerU and PaddleOCR found no venv and were skipped. GROBID was not run because there was no Java runtime. See [`BLOCKERS.md`](./BLOCKERS.md). Any statement below about the missing engines is a gap, not a result.

### Overall, speed, memory, failures

| Engine | Overall 5090 | Overall M4 | Warm s/p 5090 | Warm s/p M4 | M4 / 5090 | Peak VRAM Δ 5090 | Peak RSS Δ M4 | Fail/Empty 5090 | Fail/Empty M4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Granite-Docling V2 2B | 83.5 | not run | 9.42 | — | — | +29455 MB | — | 6.7% | not run |
| MinerU 2.5 | 83.0 | not run | — (reloads per doc) | — | — | +11170 MB | — | 0.0% | not run |
| Marker (Surya) | 80.2 | not run | 0.66 | — | — | +2 MB (idle band) | — | 0.0% | not run |
| DeepSeek-OCR (Ollama) | 76.7 | **76.8** | 1.54 | 13.28 | **8.6×** | +16844 MB | +3159 MB ¹ | 0.0% | 0.0% |
| PaddleOCR PP-StructureV3 | 70.8 | not run | 1.16 | — | — | +29965 MB | — | 0.0% | not run |
| Docling Standard | 70.7 | not run | 0.57 | — | — | +10925 MB | — | 0.0% | not run |
| PyMuPDF4LLM | 48.9 | **71.7** ² | 0.57 | 0.39 | 0.68× | +7059 MB ³ | +2336 MB | 44.4% | 0.0% |
| GROBID (references only) | — | not run | 0.12 | — | — | +1 MB | — | 33.3% of 6 | not run |

End to end (`total_wall_sec / total_pages`), DeepSeek-OCR takes 13.56 s/page on the M4 and 1.64 s/page on the 5090 (8.3×). The full 423-page pass took 95.6 min against 11.6 min.

**Memory is not comparable 1:1.** The 5090 column is a CUDA VRAM delta over the idle card. The M4 column is the peak resident memory (RSS) of the runner's process tree on unified memory, plus the Ollama server's growth for DeepSeek-OCR. RSS can miss driver-held Metal buffers (`docs/METHODOLOGY.md` §4.8).

1. **The DeepSeek-OCR M4 figure excludes the model weights.** The warmup pass had already loaded the model into Ollama before the timed run took its baseline, so the delta is working growth only: a median of +331 MB per document and a peak of +3159 MB. Ollama lists `deepseek-ocr:latest` at 6.7 GB. Budget about 6.7 GB resident plus up to about 3 GB of growth. The 5090's +16844 MB includes the model load.
2. **The PyMuPDF4LLM M4 score is not the same baseline as the 5090's.** PyMuPDF4LLM 2.2 defaults to `use_ocr=True` and calls Tesseract when it finds one. The M4 has Tesseract installed. The 5090 run evidently did not (synthetic similarity 0%, 20 of 45 documents empty). On the M4 it OCR'd the image-only pages: synthetic similarity 67.5% and no empty output. The 22.7-point overall gain (48.9 to 71.7) comes from Tesseract, not from the hardware. The same pymupdf4llm version (2.2) ran on both.
3. PyMuPDF4LLM does not use the GPU. Its 5090 VRAM delta is other activity on the card, not the engine.

**DeepSeek-OCR quality does not depend on the machine.** It is the same Ollama model on both. Unit checks are identical (83.9%), overall is 76.7 against 76.8, and synthetic similarity is 76.7% against 77.0%. The M4 only changes speed.

### Specialty winners

The M4 winner is the better of the two engines that ran. It is not a full field.

| Specialty | Winner 5090 (all engines) | Winner M4 (2 engines) | DeepSeek-OCR 5090 / M4 | PyMuPDF4LLM 5090 / M4 |
|---|---|---|---:|---:|
| `math` | Granite-Docling (90.8) | DeepSeek-OCR (83.5) | 83.5 / 83.5 | 50.7 / 64.3 |
| `finance` | Granite-Docling (92.7) | PyMuPDF4LLM (93.9) | 67.8 / 67.8 | 76.5 / 93.9 |
| `science` | MinerU 2.5 (87.2) | PyMuPDF4LLM (87.4) | 78.6 / 78.6 | 64.3 / 87.4 |
| `business` | Granite-Docling (89.5) | DeepSeek-OCR (87.3) | 87.6 / 87.3 | 51.1 / 68.6 |
| `diagrams` | Granite-Docling (81.1) | DeepSeek-OCR (66.6) | 66.3 / 66.6 | 47.4 / 63.3 |
| `pictures` | MinerU 2.5 (68.8) | DeepSeek-OCR (66.3) | 66.3 / 66.3 | 19.8 / 56.0 |

PyMuPDF4LLM's M4 finance and science wins come from Tesseract plus a clean text layer. They are not comparable with Granite's or MinerU's 5090 scores (see note 2).

### Failures

- **M4:** both engines that ran completed 45/45 documents, with no timeouts, errors or empty output. The chain's run checker flagged both as blocked. That was a false positive (see `BLOCKERS.md`). Five engines were not installed and GROBID was not run.
- **5090:** Granite-Docling lost 3 image cheat sheets (2 hit the 900 s cap, 1 hit `VlmPipeline` crashes). PyMuPDF4LLM returned empty output on 20 image-only documents. GROBID failed 2 of 6.

### Recommendation: what to run on the Mac, what to send to the 5090

The second-brain app shares the Mac's 24 GB, so the local choice is about footprint as much as score.

- **Default local ingest on the Mac: PyMuPDF4LLM with Tesseract installed.** It runs at 0.39 s/page warm with a peak of about 2.3 GB (median about 0.9 GB). It is the best of the two measured engines on finance and science, and it never returned empty output here. It emits no LaTeX (math 0%) and is weak on image cheat sheets (56.0), so treat it as the first pass, not the last.
- **DeepSeek-OCR locally for a few scanned, math-heavy or picture pages at a time.** It gives the same quality as on the 5090, at about 13 s/page (roughly 270 pages an hour) with about 7–10 GB resident in Ollama while it runs. That is acceptable for a trickle of documents. It is too slow for a backlog, and it competes with second-brain for memory.
- **Offload to the 5090 box for:**
  - backlogs and large batches: DeepSeek-OCR is 8.6× faster there, about 2,300 pages an hour;
  - anything that needs the quality leaders: Granite-Docling (83.5), MinerU (83.0) or Marker (80.2), until they are measured on the M4;
  - financial tables, because DeepSeek-OCR's TEDS-lite is 0% on both machines.
- **Next measurement.** Install the missing venvs (`bash scripts/setup_venvs.sh --engines docling,marker,mineru,paddleocr`) and rerun the M4 bake-off. Marker is the most likely to change this advice: on the 5090 it is third overall at 0.66 s/page with the smallest footprint.
