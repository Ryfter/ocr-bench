"""Apple Silicon runtime support: device plumbing, unified-memory monitor, hardware info,
granite backend selection, MinerU per-page mode, and setup script arguments. No GPU needed."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import ocr_bench
from engines import ENGINES
from engines.base import DocSpec, RunConfig


def _cfg(tmp_path: Path, **kw) -> RunConfig:
    return RunConfig(
        corpus_dir=tmp_path, results_dir=tmp_path, run_id="r", venvs_dir=tmp_path, tmp_dir=tmp_path, **kw
    )


def _argv_value(argv, flag):
    return argv[argv.index(flag) + 1]


def _runner_argv(engine_id: str, cfg: RunConfig, tmp_path: Path):
    entry = ocr_bench.CONTENDERS[engine_id]
    doc = DocSpec(slug="math-01", pdf_path=tmp_path / "a.pdf", specialty="math")
    eng = ENGINES[entry["engine"]]
    return eng.build_runner_args(entry, doc.pdf_path, tmp_path / "o.md", doc, cfg)


def _worker_argv(engine_id: str, cfg: RunConfig):
    entry = ocr_bench.CONTENDERS[engine_id]
    return ENGINES[entry["engine"]].build_worker_args(entry, cfg)


# ---- device plumbing --------------------------------------------------------

def test_cli_accepts_mps_device():
    ns = ocr_bench.build_parser().parse_args(["run", "--device", "mps"])
    assert ns.device == "mps"
    with pytest.raises(SystemExit):
        ocr_bench.build_parser().parse_args(["run", "--device", "metal"])


@pytest.mark.parametrize("engine_id", ["docling", "granite-docling", "marker"])
def test_mps_reaches_torch_engine_workers(tmp_path, engine_id):
    assert _argv_value(_worker_argv(engine_id, _cfg(tmp_path, device="mps")), "--device") == "mps"


def test_mps_reaches_mineru_cli(tmp_path):
    assert _argv_value(_runner_argv("mineru", _cfg(tmp_path, device="mps"), tmp_path), "--device") == "mps"


def test_paddleocr_runs_cpu_when_mps_requested_and_says_so(tmp_path):
    cfg = _cfg(tmp_path, device="mps")
    paddle = ENGINES["paddleocr"]
    assert _argv_value(_worker_argv("paddleocr", cfg), "--device") == "cpu"
    assert paddle.resolve_device(cfg) == "cpu"
    assert "no Metal" in paddle.device_note(cfg)
    # CUDA path is unchanged
    assert _argv_value(_worker_argv("paddleocr", _cfg(tmp_path, device="cuda")), "--device") == "cuda"
    assert paddle.device_note(_cfg(tmp_path, device="cuda")) == ""


def test_deepseek_argv_unchanged_and_device_recorded_as_ollama(tmp_path):
    cfg = _cfg(tmp_path, device="mps")
    ds = ENGINES["deepseek-ocr"]
    assert _argv_value(_worker_argv("deepseek-ocr", cfg), "--device") == "mps"
    assert ds.device_label(cfg) == "ollama-managed"


def test_skipped_engine_records_requested_and_actual_device(tmp_path):
    # No venvs exist under tmp_path, so the engine is skipped, but the device fields are still recorded.
    cfg = _cfg(tmp_path, device="mps")
    res = ENGINES["paddleocr"].run(dict(ocr_bench.CONTENDERS["paddleocr"]), [], cfg)
    d = res.to_dict()
    assert d["device_requested"] == "mps"
    assert d["device"] == "cpu"


def test_docling_runner_device_mapping():
    from runners._common import torch_device_name

    assert torch_device_name("mps") == "mps"
    assert torch_device_name("CUDA") == "cuda"
    assert torch_device_name("cpu") == "cpu"
    with pytest.raises(ValueError):
        torch_device_name("metal")
