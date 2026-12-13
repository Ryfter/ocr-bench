#!/usr/bin/env bash
# Provision isolated per-engine Python venvs for ocr-bench on macOS or Linux.
# Mirrors scripts/setup_venvs.ps1 (see docs/PARITY.md for the deliberate differences).
#
#   bash scripts/setup_venvs.sh --engines core,pymupdf4llm
#   OCR_BENCH_VENVS=./tmp/venvs bash scripts/setup_venvs.sh --engines docling,marker,mineru,paddleocr
#
# Venv root: $OCR_BENCH_VENVS (default ./tmp/venvs). Caches: $OCR_BENCH_TMP/caches (default ./tmp/caches).
# Idempotent: existing venvs are reused and `uv pip install` skips satisfied packages.
# Each engine is installed independently. A failed engine does not stop the others; the exit
# status is the number of engines that failed (0 = all ok). Written for bash 3.2 (macOS /bin/bash).

set -u

usage() {
  cat <<'EOF'
Usage: setup_venvs.sh [--engines a,b,...] [--python 3.12] [--cuda-index cu128|cpu] [--dry-run]

Engines: core pymupdf4llm docling granite-docling marker mineru paddleocr
         (deepseek-ocr and grobid run from the core venv)
  --engines     comma-separated subset (default: core,pymupdf4llm)
  --python      Python version for new venvs (default: 3.12)
  --cuda-index  Linux only: PyTorch wheel index for CUDA (default: cu128; "cpu" for CPU wheels).
                Ignored on macOS, where PyPI torch ships the MPS backend.
  --dry-run     print the commands without running them
EOF
}

ENGINES="core,pymupdf4llm"
PYTHON_VERSION="3.12"
CUDA_INDEX="cu128"
DRY_RUN=0

while [ $# -gt 0 ]; do
  case "$1" in
    --engines) [ $# -ge 2 ] || { echo "error: --engines needs a value" >&2; exit 64; }; ENGINES="$2"; shift 2 ;;
    --engines=*) ENGINES="${1#*=}"; shift ;;
    --python) [ $# -ge 2 ] || { echo "error: --python needs a value" >&2; exit 64; }; PYTHON_VERSION="$2"; shift 2 ;;
    --python=*) PYTHON_VERSION="${1#*=}"; shift ;;
    --cuda-index) [ $# -ge 2 ] || { echo "error: --cuda-index needs a value" >&2; exit 64; }; CUDA_INDEX="$2"; shift 2 ;;
    --cuda-index=*) CUDA_INDEX="${1#*=}"; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "error: unknown argument: $1" >&2; usage >&2; exit 64 ;;
  esac
done

REPO_ROOT=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
VENV_ROOT="${OCR_BENCH_VENVS:-./tmp/venvs}"
TMP_ROOT="${OCR_BENCH_TMP:-./tmp}"
CACHE_ROOT="${TMP_ROOT}/caches"
OS_NAME=$(uname -s)
ARCH=$(uname -m)
APPLE_SILICON=0
if [ "$OS_NAME" = "Darwin" ] && [ "$ARCH" = "arm64" ]; then
  APPLE_SILICON=1
fi

export UV_CACHE_DIR="${CACHE_ROOT}/uv"
export PIP_CACHE_DIR="${CACHE_ROOT}/pip"
export HF_HOME="${CACHE_ROOT}/hf"
export TORCH_HOME="${CACHE_ROOT}/torch"
export XDG_CACHE_HOME="${CACHE_ROOT}/xdg"
export MODELSCOPE_CACHE="${CACHE_ROOT}/modelscope"
export PADDLE_HOME="${CACHE_ROOT}/paddle"
export PADDLEX_HOME="${CACHE_ROOT}/paddlex"
# PaddleX 3 reads weights from PADDLE_PDX_CACHE_HOME. Match the runner's layout (engines/base.py).
export PADDLE_PDX_CACHE_HOME="${TMP_ROOT}/home/.paddlex"

run() {
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "+ $*"
    return 0
  fi
  "$@"
}

venv_python() {
  echo "${VENV_ROOT}/$1/bin/python"
}

ensure_venv() {
  local py
  py=$(venv_python "$1")
  if [ "$DRY_RUN" -eq 0 ] && [ -x "$py" ]; then
    return 0
  fi
  echo "==> creating venv '$1' (Python ${PYTHON_VERSION})"
  run uv venv "${VENV_ROOT}/$1" --python "$PYTHON_VERSION"
}

install_torch() {
  if [ "$OS_NAME" = "Darwin" ] || [ "$CUDA_INDEX" = "cpu" ]; then
    run uv pip install --python "$1" torch torchvision
  else
    run uv pip install --python "$1" torch torchvision --index-url "https://download.pytorch.org/whl/${CUDA_INDEX}"
  fi
}

check_import() {
  run "$1" -c "$2"
}

# Each install_<engine> returns nonzero on the first failing step.
install_core() {
  local py; py=$(venv_python core)
  ensure_venv core || return 1
  run uv pip install --python "$py" -e "${REPO_ROOT}[dev]" pillow || return 1
  check_import "$py" "import pymupdf, rapidfuzz, pytest, PIL; print('core_ok')"
}

install_pymupdf4llm() {
  local py; py=$(venv_python pymupdf4llm)
  ensure_venv pymupdf4llm || return 1
  run uv pip install --python "$py" pymupdf pymupdf4llm || return 1
  check_import "$py" "import pymupdf4llm; print('pymupdf4llm_ok')"
}

# docling and granite-docling share one venv. On Apple Silicon it also gets mlx-vlm so the
# granite runner can use the MLX backend (--granite-backend auto|mlx).
install_docling() {
  local py; py=$(venv_python docling)
  ensure_venv docling || return 1
  install_torch "$py" || return 1
  run uv pip install --python "$py" docling || return 1
  if [ "$APPLE_SILICON" -eq 1 ]; then
    run uv pip install --python "$py" mlx-vlm || return 1
    check_import "$py" "import torch, docling, mlx_vlm; print('docling_ok mps=', torch.backends.mps.is_available())"
  else
    check_import "$py" "import torch, docling; print('docling_ok cuda=', torch.cuda.is_available())"
  fi
}

install_marker() {
  local py; py=$(venv_python marker)
  ensure_venv marker || return 1
  install_torch "$py" || return 1
  run uv pip install --python "$py" marker-pdf pymupdf || return 1
  check_import "$py" "import marker, pymupdf; print('marker_ok')"
}

# macOS gets the pipeline backend only (the vlm extras target CUDA). Linux mirrors the .ps1.
install_mineru() {
  local py; py=$(venv_python mineru)
  ensure_venv mineru || return 1
  install_torch "$py" || return 1
  if [ "$OS_NAME" = "Darwin" ]; then
    run uv pip install --python "$py" "mineru[pipeline]" pymupdf || return 1
  else
    run uv pip install --python "$py" "mineru[core]" pymupdf || return 1
  fi
  check_import "$py" "import mineru, pymupdf; print('mineru_ok')"
}

# PaddlePaddle has no Metal build. macOS arm64 uses the CPU wheel; the engine runs it on CPU
# and records that when --device mps is requested.
install_paddleocr() {
  local py; py=$(venv_python paddleocr)
  ensure_venv paddleocr || return 1
  if [ "$OS_NAME" = "Darwin" ] || [ "$CUDA_INDEX" = "cpu" ]; then
    run uv pip install --python "$py" paddlepaddle "paddleocr[doc-parser]" pymupdf || return 1
  else
    run uv pip install --python "$py" paddlepaddle-gpu "paddleocr[doc-parser]" pymupdf || return 1
  fi
  check_import "$py" "import paddle, paddleocr; print('paddleocr_ok')"
}

if [ "$DRY_RUN" -eq 0 ]; then
  if ! command -v uv >/dev/null 2>&1; then
    echo "error: uv not found on PATH (https://docs.astral.sh/uv/)" >&2
    exit 69
  fi
  mkdir -p "$VENV_ROOT" "$UV_CACHE_DIR" "$PIP_CACHE_DIR" "$HF_HOME" "$TORCH_HOME" "$XDG_CACHE_HOME" \
    "$MODELSCOPE_CACHE" "$PADDLE_HOME" "$PADDLEX_HOME" "$PADDLE_PDX_CACHE_HOME"
fi

SUMMARY=""
FAILED=0
DONE_LIST=","

IFS=',' read -r -a ENGINE_LIST <<< "$ENGINES"
for raw in "${ENGINE_LIST[@]}"; do
  eng=$(echo "$raw" | tr '[:upper:]' '[:lower:]' | tr -d '[:space:]')
  [ -n "$eng" ] || continue
  case "$eng" in
    granite-docling|granite-docling-258m) target=docling ;;
    deepseek-ocr|grobid) target=core ;;
    *) target="$eng" ;;
  esac
  case "$DONE_LIST" in *",${target},"*) continue ;; esac
  DONE_LIST="${DONE_LIST}${target},"
  case "$target" in
    core|pymupdf4llm|docling|marker|mineru|paddleocr)
      echo "==> ${target}"
      if "install_${target}"; then
        status="ok"
      else
        status="FAILED"
        FAILED=$((FAILED + 1))
      fi
      ;;
    *)
      status="FAILED (unknown engine)"
      FAILED=$((FAILED + 1))
      ;;
  esac
  SUMMARY="${SUMMARY}setup ${target}: ${status}
"
done

echo
echo "== setup summary (venvs: ${VENV_ROOT}) =="
printf '%s' "$SUMMARY"
[ "$FAILED" -gt 125 ] && FAILED=125
exit "$FAILED"
