# ocr-bench combined scoresheet

Built by `ocr-bench evals rebuild` from `results/evals.json`. Running rebuild again writes the same bytes.

## Targets

| Target | Label | Run | Corpus |
|---|---|---|---|
| `firefly-rtx5090` | RTX 5090 32 GB | `results/p4-full` | ocr-bench-v1 v1 |

## Leaderboard

| Target | Rank | Engine | Overall | Warm s/p | Fail/Empty | Mem |
|---|---:|---|---:|---:|---:|---:|
| `firefly-rtx5090` | 1 | **Granite-Docling V2 2B** (`granite-docling`) | 83.5 | 9.42 | 6.7% | +29455 MB |
| `firefly-rtx5090` | 2 | **MinerU 2.5** (`mineru`) | 83.0 | — | 0.0% | +11170 MB |
| `firefly-rtx5090` | 3 | **Marker (Surya)** (`marker`) | 80.2 | 0.66 | 0.0% | +2 MB |
| `firefly-rtx5090` | 4 | **DeepSeek-OCR (Ollama)** (`deepseek-ocr`) | 76.7 | 1.54 | 0.0% | +16844 MB |
| `firefly-rtx5090` | 5 | **PaddleOCR PP-StructureV3** (`paddleocr`) | 70.8 | 1.16 | 0.0% | +29965 MB |
| `firefly-rtx5090` | 6 | **Docling Standard** (`docling`) | 70.7 | 0.57 | 0.0% | +10925 MB |
| `firefly-rtx5090` | 7 | **PyMuPDF4LLM (CPU baseline)** (`pymupdf4llm`) | 48.9 | 0.57 | 44.4% | +7059 MB |
| `firefly-rtx5090` | ref-only | **GROBID (Science Refs)** (`grobid`) | — | 0.12 | 33.3% | +1 MB |

## Specialty scores

### math

| Target | Engine | Score |
|---|---|---:|
| `firefly-rtx5090` | `granite-docling` | 90.8 |
| `firefly-rtx5090` | `mineru` | 87.0 |
| `firefly-rtx5090` | `deepseek-ocr` | 83.5 |
| `firefly-rtx5090` | `paddleocr` | 74.7 |
| `firefly-rtx5090` | `marker` | 70.9 |
| `firefly-rtx5090` | `docling` | 60.5 |
| `firefly-rtx5090` | `pymupdf4llm` | 50.7 |

### finance

| Target | Engine | Score |
|---|---|---:|
| `firefly-rtx5090` | `granite-docling` | 92.7 |
| `firefly-rtx5090` | `mineru` | 90.8 |
| `firefly-rtx5090` | `marker` | 90.3 |
| `firefly-rtx5090` | `docling` | 80.8 |
| `firefly-rtx5090` | `pymupdf4llm` | 76.5 |
| `firefly-rtx5090` | `paddleocr` | 72.5 |
| `firefly-rtx5090` | `deepseek-ocr` | 67.8 |

### science

| Target | Engine | Score |
|---|---|---:|
| `firefly-rtx5090` | `mineru` | 87.2 |
| `firefly-rtx5090` | `marker` | 86.0 |
| `firefly-rtx5090` | `granite-docling` | 81.0 |
| `firefly-rtx5090` | `paddleocr` | 79.5 |
| `firefly-rtx5090` | `deepseek-ocr` | 78.6 |
| `firefly-rtx5090` | `docling` | 77.6 |
| `firefly-rtx5090` | `pymupdf4llm` | 64.3 |

### business

| Target | Engine | Score |
|---|---|---:|
| `firefly-rtx5090` | `granite-docling` | 89.5 |
| `firefly-rtx5090` | `marker` | 87.8 |
| `firefly-rtx5090` | `deepseek-ocr` | 87.6 |
| `firefly-rtx5090` | `mineru` | 84.1 |
| `firefly-rtx5090` | `docling` | 77.2 |
| `firefly-rtx5090` | `paddleocr` | 70.3 |
| `firefly-rtx5090` | `pymupdf4llm` | 51.1 |

### diagrams

| Target | Engine | Score |
|---|---|---:|
| `firefly-rtx5090` | `granite-docling` | 81.1 |
| `firefly-rtx5090` | `marker` | 74.9 |
| `firefly-rtx5090` | `mineru` | 67.4 |
| `firefly-rtx5090` | `deepseek-ocr` | 66.3 |
| `firefly-rtx5090` | `docling` | 58.7 |
| `firefly-rtx5090` | `paddleocr` | 48.1 |
| `firefly-rtx5090` | `pymupdf4llm` | 47.4 |

### pictures

| Target | Engine | Score |
|---|---|---:|
| `firefly-rtx5090` | `mineru` | 68.8 |
| `firefly-rtx5090` | `deepseek-ocr` | 66.3 |
| `firefly-rtx5090` | `marker` | 65.2 |
| `firefly-rtx5090` | `docling` | 62.3 |
| `firefly-rtx5090` | `paddleocr` | 58.7 |
| `firefly-rtx5090` | `granite-docling` | 47.8 |
| `firefly-rtx5090` | `pymupdf4llm` | 19.8 |

## Degradation

| Target | Engine | 150 DPI sim | 96 DPI sim | Delta (96−150) |
|---|---|---:|---:|---:|
| `firefly-rtx5090` | `granite-docling` | 86.2% | 85.5% | -0.7 pts |
| `firefly-rtx5090` | `mineru` | 83.2% | 82.7% | -0.6 pts |
| `firefly-rtx5090` | `marker` | 84.5% | 84.2% | -0.3 pts |
| `firefly-rtx5090` | `deepseek-ocr` | 76.4% | 76.9% | +0.5 pts |
| `firefly-rtx5090` | `paddleocr` | 75.6% | 74.2% | -1.4 pts |
| `firefly-rtx5090` | `docling` | 77.3% | 77.0% | -0.3 pts |
| `firefly-rtx5090` | `pymupdf4llm` | 0.0% | 0.0% | +0.0 pts |
| `firefly-rtx5090` | `grobid` | — | — | — |

## References

| Target | Engine | Ref score | Docs |
|---|---|---:|---:|
| `firefly-rtx5090` | `granite-docling` | 42.0% | 4 |
| `firefly-rtx5090` | `mineru` | 86.6% | 4 |
| `firefly-rtx5090` | `marker` | 52.6% | 4 |
| `firefly-rtx5090` | `deepseek-ocr` | 46.9% | 4 |
| `firefly-rtx5090` | `paddleocr` | 74.5% | 4 |
| `firefly-rtx5090` | `docling` | 47.0% | 4 |
| `firefly-rtx5090` | `pymupdf4llm` | — | — |
| `firefly-rtx5090` | `grobid` | 67.7% | 4 |
