# ocr-bench combined scoresheet

Built by `ocr-bench evals rebuild` from `results/evals.json`. Running rebuild again writes the same bytes.

## Targets

| Target | Label | Run | Corpus |
|---|---|---|---|
| `apple-m4-24gb` | Apple M4 24 GB | `results/apple-m4-24gb` | ocr-bench-v1 v1 |
| `rtx-5090-32gb` | RTX 5090 32 GB | `results/p4-full` | ocr-bench-v1 v1 |

## Leaderboard

| Target | Rank | Engine | Overall | Warm s/p | Total Wall | Fail/Empty | Mem |
|---|---:|---|---:|---:|---:|---:|---:|
| `apple-m4-24gb` | 1 | **Granite-Docling V2 2B** (`granite-docling`) | 87.5 | 22.81 | 2h 42m | 0.0% | +5499 MB (RSS) |
| `apple-m4-24gb` | 2 | **MinerU 2.5** (`mineru`) | 81.5 | — | 11m 47s | 0.0% | +5482 MB (RSS) |
| `apple-m4-24gb` | 3 | **Marker (Surya)** (`marker`) | 78.7 | 0.26 | 1m 46s | 0.0% | +2459 MB (RSS) |
| `apple-m4-24gb` | 4 | **DeepSeek-OCR (Ollama)** (`deepseek-ocr`) | 76.8 | 13.28 | 1h 35m | 0.0% | +3159 MB (RSS) |
| `apple-m4-24gb` | 5 | **PyMuPDF4LLM (CPU baseline)** (`pymupdf4llm`) | 71.7 | 0.39 | 3m 0s | 0.0% | +2336 MB (RSS) |
| `apple-m4-24gb` | 6 | **Docling Standard** (`docling`) | 70.5 | 2.57 | 11m 25s | 0.0% | +6214 MB (RSS) |
| `apple-m4-24gb` | 7 | **PaddleOCR PP-StructureV3** (`paddleocr`) | 69.2 | 26.63 | 7h 26m | 4.4% | +18608 MB (RSS) |
| `rtx-5090-32gb` | 1 | **Granite-Docling V2 2B** (`granite-docling`) | 83.5 | 9.42 | 1h 31m | 6.7% | +29455 MB |
| `rtx-5090-32gb` | 2 | **MinerU 2.5** (`mineru`) | 83.0 | — | 20m 25s | 0.0% | +11170 MB |
| `rtx-5090-32gb` | 3 | **Marker (Surya)** (`marker`) | 80.2 | 0.66 | 5m 24s | 0.0% | +2 MB |
| `rtx-5090-32gb` | 4 | **DeepSeek-OCR (Ollama)** (`deepseek-ocr`) | 76.7 | 1.54 | 11m 34s | 0.0% | +16844 MB |
| `rtx-5090-32gb` | 5 | **PaddleOCR PP-StructureV3** (`paddleocr`) | 70.8 | 1.16 | 10m 44s | 0.0% | +29965 MB |
| `rtx-5090-32gb` | 6 | **Docling Standard** (`docling`) | 70.7 | 0.57 | 3m 39s | 0.0% | +10925 MB |
| `rtx-5090-32gb` | 7 | **PyMuPDF4LLM (CPU baseline)** (`pymupdf4llm`) | 48.9 | 0.57 | 4m 24s | 44.4% | +7059 MB |
| `rtx-5090-32gb` | ref-only | **GROBID (Science Refs)** (`grobid`) | — | 0.12 | 11s | 33.3% | +1 MB |

Memory marked `(RSS)` is the runner process tree's peak resident memory on unified memory. It is not comparable 1:1 with a CUDA VRAM delta. See `docs/METHODOLOGY.md`.

## Specialty scores

### math

| Target | Engine | Score |
|---|---|---:|
| `apple-m4-24gb` | `granite-docling` | 90.8 |
| `apple-m4-24gb` | `mineru` | 86.5 |
| `apple-m4-24gb` | `deepseek-ocr` | 83.5 |
| `apple-m4-24gb` | `paddleocr` | 74.8 |
| `apple-m4-24gb` | `marker` | 66.7 |
| `apple-m4-24gb` | `pymupdf4llm` | 64.3 |
| `apple-m4-24gb` | `docling` | 60.0 |
| `rtx-5090-32gb` | `granite-docling` | 90.8 |
| `rtx-5090-32gb` | `mineru` | 87.0 |
| `rtx-5090-32gb` | `deepseek-ocr` | 83.5 |
| `rtx-5090-32gb` | `paddleocr` | 74.7 |
| `rtx-5090-32gb` | `marker` | 70.9 |
| `rtx-5090-32gb` | `docling` | 60.5 |
| `rtx-5090-32gb` | `pymupdf4llm` | 50.7 |

### finance

| Target | Engine | Score |
|---|---|---:|
| `apple-m4-24gb` | `pymupdf4llm` | 93.9 |
| `apple-m4-24gb` | `granite-docling` | 92.7 |
| `apple-m4-24gb` | `marker` | 90.8 |
| `apple-m4-24gb` | `mineru` | 89.6 |
| `apple-m4-24gb` | `docling` | 80.8 |
| `apple-m4-24gb` | `paddleocr` | 72.4 |
| `apple-m4-24gb` | `deepseek-ocr` | 67.8 |
| `rtx-5090-32gb` | `granite-docling` | 92.7 |
| `rtx-5090-32gb` | `mineru` | 90.8 |
| `rtx-5090-32gb` | `marker` | 90.3 |
| `rtx-5090-32gb` | `docling` | 80.8 |
| `rtx-5090-32gb` | `pymupdf4llm` | 76.5 |
| `rtx-5090-32gb` | `paddleocr` | 72.5 |
| `rtx-5090-32gb` | `deepseek-ocr` | 67.8 |

### science

| Target | Engine | Score |
|---|---|---:|
| `apple-m4-24gb` | `mineru` | 88.6 |
| `apple-m4-24gb` | `pymupdf4llm` | 87.4 |
| `apple-m4-24gb` | `marker` | 86.1 |
| `apple-m4-24gb` | `granite-docling` | 80.9 |
| `apple-m4-24gb` | `paddleocr` | 79.2 |
| `apple-m4-24gb` | `deepseek-ocr` | 78.6 |
| `apple-m4-24gb` | `docling` | 77.1 |
| `rtx-5090-32gb` | `mineru` | 87.2 |
| `rtx-5090-32gb` | `marker` | 86.0 |
| `rtx-5090-32gb` | `granite-docling` | 81.0 |
| `rtx-5090-32gb` | `paddleocr` | 79.5 |
| `rtx-5090-32gb` | `deepseek-ocr` | 78.6 |
| `rtx-5090-32gb` | `docling` | 77.6 |
| `rtx-5090-32gb` | `pymupdf4llm` | 64.3 |

### business

| Target | Engine | Score |
|---|---|---:|
| `apple-m4-24gb` | `granite-docling` | 89.5 |
| `apple-m4-24gb` | `marker` | 87.8 |
| `apple-m4-24gb` | `deepseek-ocr` | 87.3 |
| `apple-m4-24gb` | `mineru` | 83.9 |
| `apple-m4-24gb` | `docling` | 77.2 |
| `apple-m4-24gb` | `paddleocr` | 70.3 |
| `apple-m4-24gb` | `pymupdf4llm` | 68.6 |
| `rtx-5090-32gb` | `granite-docling` | 89.5 |
| `rtx-5090-32gb` | `marker` | 87.8 |
| `rtx-5090-32gb` | `deepseek-ocr` | 87.6 |
| `rtx-5090-32gb` | `mineru` | 84.1 |
| `rtx-5090-32gb` | `docling` | 77.2 |
| `rtx-5090-32gb` | `paddleocr` | 70.3 |
| `rtx-5090-32gb` | `pymupdf4llm` | 51.1 |

### diagrams

| Target | Engine | Score |
|---|---|---:|
| `apple-m4-24gb` | `granite-docling` | 81.3 |
| `apple-m4-24gb` | `marker` | 71.0 |
| `apple-m4-24gb` | `deepseek-ocr` | 66.6 |
| `apple-m4-24gb` | `mineru` | 66.6 |
| `apple-m4-24gb` | `pymupdf4llm` | 63.3 |
| `apple-m4-24gb` | `docling` | 58.7 |
| `apple-m4-24gb` | `paddleocr` | 47.6 |
| `rtx-5090-32gb` | `granite-docling` | 81.1 |
| `rtx-5090-32gb` | `marker` | 74.9 |
| `rtx-5090-32gb` | `mineru` | 67.4 |
| `rtx-5090-32gb` | `deepseek-ocr` | 66.3 |
| `rtx-5090-32gb` | `docling` | 58.7 |
| `rtx-5090-32gb` | `paddleocr` | 48.1 |
| `rtx-5090-32gb` | `pymupdf4llm` | 47.4 |

### pictures

| Target | Engine | Score |
|---|---|---:|
| `apple-m4-24gb` | `granite-docling` | 75.5 |
| `apple-m4-24gb` | `deepseek-ocr` | 66.3 |
| `apple-m4-24gb` | `marker` | 65.5 |
| `apple-m4-24gb` | `docling` | 62.3 |
| `apple-m4-24gb` | `mineru` | 60.1 |
| `apple-m4-24gb` | `pymupdf4llm` | 56.0 |
| `apple-m4-24gb` | `paddleocr` | 46.9 |
| `rtx-5090-32gb` | `mineru` | 68.8 |
| `rtx-5090-32gb` | `deepseek-ocr` | 66.3 |
| `rtx-5090-32gb` | `marker` | 65.2 |
| `rtx-5090-32gb` | `docling` | 62.3 |
| `rtx-5090-32gb` | `paddleocr` | 58.7 |
| `rtx-5090-32gb` | `granite-docling` | 47.8 |
| `rtx-5090-32gb` | `pymupdf4llm` | 19.8 |

## Degradation

| Target | Engine | 150 DPI sim | 96 DPI sim | Delta (96−150) |
|---|---|---:|---:|---:|
| `apple-m4-24gb` | `granite-docling` | 86.2% | 85.7% | -0.5 pts |
| `apple-m4-24gb` | `mineru` | 80.3% | 81.5% | +1.2 pts |
| `apple-m4-24gb` | `marker` | 84.5% | 84.2% | -0.3 pts |
| `apple-m4-24gb` | `deepseek-ocr` | 76.7% | 77.4% | +0.7 pts |
| `apple-m4-24gb` | `pymupdf4llm` | 66.4% | 68.6% | +2.3 pts |
| `apple-m4-24gb` | `docling` | 77.5% | 75.9% | -1.5 pts |
| `apple-m4-24gb` | `paddleocr` | 75.6% | 73.8% | -1.8 pts |
| `rtx-5090-32gb` | `granite-docling` | 86.2% | 85.5% | -0.7 pts |
| `rtx-5090-32gb` | `mineru` | 83.2% | 82.7% | -0.6 pts |
| `rtx-5090-32gb` | `marker` | 84.5% | 84.2% | -0.3 pts |
| `rtx-5090-32gb` | `deepseek-ocr` | 76.4% | 76.9% | +0.5 pts |
| `rtx-5090-32gb` | `paddleocr` | 75.6% | 74.2% | -1.4 pts |
| `rtx-5090-32gb` | `docling` | 77.3% | 77.0% | -0.3 pts |
| `rtx-5090-32gb` | `pymupdf4llm` | 0.0% | 0.0% | +0.0 pts |
| `rtx-5090-32gb` | `grobid` | — | — | — |

## References

| Target | Engine | Ref score | Docs |
|---|---|---:|---:|
| `apple-m4-24gb` | `granite-docling` | 42.0% | 4 |
| `apple-m4-24gb` | `mineru` | 86.6% | 4 |
| `apple-m4-24gb` | `marker` | 52.6% | 4 |
| `apple-m4-24gb` | `deepseek-ocr` | 46.9% | 4 |
| `apple-m4-24gb` | `pymupdf4llm` | — | — |
| `apple-m4-24gb` | `docling` | 47.0% | 4 |
| `apple-m4-24gb` | `paddleocr` | 75.1% | 4 |
| `rtx-5090-32gb` | `granite-docling` | 42.0% | 4 |
| `rtx-5090-32gb` | `mineru` | 86.6% | 4 |
| `rtx-5090-32gb` | `marker` | 52.6% | 4 |
| `rtx-5090-32gb` | `deepseek-ocr` | 46.9% | 4 |
| `rtx-5090-32gb` | `paddleocr` | 74.5% | 4 |
| `rtx-5090-32gb` | `docling` | 47.0% | 4 |
| `rtx-5090-32gb` | `pymupdf4llm` | — | — |
| `rtx-5090-32gb` | `grobid` | 67.7% | 4 |
