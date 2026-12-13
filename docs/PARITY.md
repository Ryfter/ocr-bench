# Parity ledger

Parallel implementations and how they deliberately differ. When you change one member of a
set, change the others in the same commit or add a row here saying why not.

## `venv-setup`: `scripts/setup_venvs.ps1` (Windows) and `scripts/setup_venvs.sh` (macOS, Linux)

| Behavior | `.ps1` | `.sh` | Status |
|---|---|---|---|
| Tooling | uv, Python 3.12 (`-PythonVersion`) | uv, Python 3.12 (`--python`) | Same |
| Engine subset | `-Engines a,b` | `--engines a,b` | Same |
| Venv root | `<TempRoot>\venvs` (`-TempRoot`, default `$OCR_BENCH_TMP` or `.\tmp`) | `$OCR_BENCH_VENVS`, default `./tmp/venvs` | Diverges by design: `.sh` reads the same variable as `ocr-bench run --venvs`. Both defaults resolve to `tmp/venvs`. |
| Caches | `<TempRoot>\caches` | `$OCR_BENCH_TMP/caches` (default `./tmp/caches`) | Same |
| `core` venv | `pymupdf pillow rapidfuzz pytest` | repo installed editable with `[dev]` (pytest), plus `pillow` | Diverges by design: `.sh` runs the test suite from the `core` venv. |
| torch | CUDA wheel index (`-CudaIndex`, default `cu128`) | macOS: PyPI torch (ships MPS). Linux: CUDA index (`--cuda-index`, default `cu128`) | Diverges by design: no CUDA on macOS. |
| `docling` venv | docling | docling, plus `mlx-vlm` on Apple Silicon | Diverges by design: Granite-Docling's MLX backend. |
| `mineru` venv | `mineru[core]` | macOS: `mineru[pipeline]`. Linux: `mineru[core]` | Diverges by design: the VLM extras target CUDA. |
| `paddleocr` venv | `paddlepaddle-gpu`, or the pinned Windows CUDA 12.9 wheel on 50-series GPUs | macOS: CPU `paddlepaddle` (arm64 wheel). Linux: `paddlepaddle-gpu` (`--cuda-index cpu` for CPU) | Diverges by design: no Metal build of Paddle, and the pinned wheel is Windows-only. |
| Engine aliases | unknown names warn (`deepseek-ocr`, `grobid` use `core`) | `granite-docling*` maps to `docling`; `deepseek-ocr`, `grobid` map to `core`; each venv built once | Diverges by design |
| Failure handling | stops on the first PowerShell error | each engine independent; prints `setup <engine>: ok/FAILED` per engine; exit status = number of failed engines | Diverges by design |
| Import smoke check | docling only | every engine | Diverges by design |
| `--dry-run` | not available | prints commands without running them (used by the tests) | Diverges by design |
