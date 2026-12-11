<#
.SYNOPSIS
    Provision isolated per-engine Python venvs under a configurable temp directory.
    Routes every package and model cache inside $TempRoot\caches so nothing
    pollutes user home directories.

.EXAMPLE
    .\scripts\setup_venvs.ps1 -TempRoot .\tmp -Engines pymupdf4llm,docling
    .\scripts\setup_venvs.ps1 -TempRoot $env:OCR_BENCH_TMP -Engines pymupdf4llm,docling,marker,mineru,paddleocr -CudaIndex cu128

.PARAMETER PaddleGpu
    auto (default): use the pinned CUDA 12.9 wheel when nvidia-smi reports compute
    capability 12.x (RTX 50-series), otherwise the PyPI paddlepaddle-gpu package.
    blackwell: always use the pinned CUDA 12.9 wheel. pypi: always use PyPI.
    PyPI paddlepaddle-gpu 2.6.2 does not run on 50-series GPUs.
#>
param(
    [string]$TempRoot = $(if ($env:OCR_BENCH_TMP) { $env:OCR_BENCH_TMP } else { ".\tmp" }),
    [string]$Engines = "pymupdf4llm,docling",
    [string]$PythonVersion = "3.12",
    [string]$CudaIndex = "cu128",
    [ValidateSet("auto", "blackwell", "pypi")]
    [string]$PaddleGpu = "auto"
)

# PaddlePaddle's Windows CUDA 12.9 build for 50-series GPUs (the wheel the p4-full bake-off used),
# paired with the PaddleOCR and PaddleX versions that run used (both 3.8.0). Wheels exist for cp310 and cp312.
$PaddleBlackwellWheelBase = "https://paddle-qa.bj.bcebos.com/paddle-pipeline/Develop-TagBuild-Training-Windows-Gpu-Cuda12.9-Cudnn9.9-Trt10.5-Mkl-Avx-VS2019-SelfBuiltPypiUse/86d658f56ebf3a5a7b2b33ace48f22d10680d311"
$PaddleBlackwellVersion = "3.0.0.dev20250717"
$PaddleXVersion = "3.8.0"

$ErrorActionPreference = "Stop"

$TmpAbs = [System.IO.Path]::GetFullPath($TempRoot)
$VenvRoot = Join-Path $TmpAbs "venvs"
$CacheRoot = Join-Path $TmpAbs "caches"

New-Item -ItemType Directory -Force -Path $VenvRoot, `
    (Join-Path $CacheRoot "uv"), `
    (Join-Path $CacheRoot "pip"), `
    (Join-Path $CacheRoot "hf"), `
    (Join-Path $CacheRoot "torch"), `
    (Join-Path $CacheRoot "xdg"), `
    (Join-Path $CacheRoot "modelscope"), `
    (Join-Path $CacheRoot "paddle"), `
    (Join-Path $CacheRoot "paddlex") | Out-Null

$env:UV_CACHE_DIR = Join-Path $CacheRoot "uv"
$env:PIP_CACHE_DIR = Join-Path $CacheRoot "pip"
$env:HF_HOME = Join-Path $CacheRoot "hf"
$env:TORCH_HOME = Join-Path $CacheRoot "torch"
$env:XDG_CACHE_HOME = Join-Path $CacheRoot "xdg"
$env:MODELSCOPE_CACHE = Join-Path $CacheRoot "modelscope"
$env:PADDLE_HOME = Join-Path $CacheRoot "paddle"
$env:PADDLEX_HOME = Join-Path $CacheRoot "paddlex"
# PaddleX 3 reads weights from PADDLE_PDX_CACHE_HOME, not PADDLEX_HOME. Match the runner's layout.
$env:PADDLE_PDX_CACHE_HOME = Join-Path $TmpAbs "home\.paddlex"

function Ensure-Venv([string]$Name) {
    $vdir = Join-Path $VenvRoot $Name
    $py = Join-Path $vdir "Scripts\python.exe"
    if (-not (Test-Path $py)) {
        Write-Host "==> Creating venv '$Name' at $vdir (Python $PythonVersion)"
        uv venv $vdir --python $PythonVersion
    }
    return $py
}

function Test-Blackwell {
    $smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
    if (-not $smi) { return $false }
    $cap = (& nvidia-smi --query-gpu=compute_cap --format=csv,noheader 2>$null | Select-Object -First 1)
    return ($cap -and $cap.Trim().StartsWith("12."))
}

function Install-TorchCuda([string]$PyExe) {
    if ($CudaIndex -eq "cpu") {
        uv pip install --python $PyExe torch torchvision
    } else {
        uv pip install --python $PyExe torch torchvision --index-url "https://download.pytorch.org/whl/$CudaIndex"
    }
}

foreach ($eng in ($Engines -split ",")) {
    $e = $eng.Trim().ToLower()
    if (-not $e) { continue }
    switch ($e) {
        "core" {
            $py = Ensure-Venv "core"
            uv pip install --python $py pymupdf pillow rapidfuzz pytest
        }
        "pymupdf4llm" {
            $py = Ensure-Venv "pymupdf4llm"
            uv pip install --python $py pymupdf pymupdf4llm
        }
        "docling" {
            $py = Ensure-Venv "docling"
            Install-TorchCuda $py
            uv pip install --python $py docling
            & $py -c "import torch, docling; print('docling_ok', getattr(docling, '__version__', '?'), 'cuda=', torch.cuda.is_available())"
        }
        "mineru" {
            $py = Ensure-Venv "mineru"
            Install-TorchCuda $py
            uv pip install --python $py "mineru[core]" pymupdf
        }
        "marker" {
            $py = Ensure-Venv "marker"
            Install-TorchCuda $py
            uv pip install --python $py marker-pdf pymupdf
        }
        "paddleocr" {
            $py = Ensure-Venv "paddleocr"
            $useWheel = ($PaddleGpu -eq "blackwell") -or ($PaddleGpu -eq "auto" -and (Test-Blackwell))
            if ($useWheel) {
                $tag = "cp" + ($PythonVersion -replace "\.", "")
                $wheel = "$PaddleBlackwellWheelBase/paddlepaddle_gpu-$PaddleBlackwellVersion-$tag-$tag-win_amd64.whl"
                Write-Host "==> 50-series GPU: installing pinned Paddle CUDA 12.9 wheel ($tag)"
                uv pip install --python $py $wheel
                uv pip install --python $py "paddleocr==$PaddleXVersion" "paddlex[ocr]==$PaddleXVersion" pymupdf
            } else {
                uv pip install --python $py paddlepaddle-gpu paddleocr pymupdf
            }
        }
        default {
            Write-Warning "Unknown engine '$e' (deepseek-ocr and grobid use the 'core' venv)."
        }
    }
}

Write-Host "Setup complete under $VenvRoot"
