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


# ---- unified-memory monitor -------------------------------------------------

def _ps(rows):
    """Render `ps -A -o pid=,ppid=,rss=,comm=` output. rss is in KiB, comm may contain spaces."""
    return "\n".join(f"{pid:>6} {ppid:>6} {rss:>9} {comm}" for pid, ppid, rss, comm in rows) + "\n"


def _sampler(tables):
    it = iter(tables)
    last = {"t": tables[-1]}

    def fn():
        try:
            last["t"] = next(it)
        except StopIteration:
            pass
        return last["t"]

    return fn


def _wait_samples(mon, n=6):
    import time

    deadline = time.time() + 2.0
    while mon.samples < n and time.time() < deadline:
        time.sleep(0.005)


def test_rss_monitor_sums_runner_process_tree():
    from engines.base import RssMonitor

    other = (1, 0, 999_999, "/sbin/launchd")
    tables = [
        _ps([other]),  # start(): runner not spawned yet
        _ps([other, (100, 1, 200 * 1024, "python"), (101, 100, 50 * 1024, "python")]),
        _ps([other, (100, 1, 900 * 1024, "python"), (101, 100, 124 * 1024, "python"),
             (102, 101, 0, "/opt/tool with space/bin/helper"), (300, 1, 4_000_000, "unrelated")]),
        _ps([other, (100, 1, 300 * 1024, "python")]),
    ]
    mon = RssMonitor(root_pid_fn=lambda: 100, interval=0.001, table_fn=_sampler(tables))
    mon.start()
    _wait_samples(mon)
    peak, base, delta = mon.stop()
    assert base == 0.0
    assert peak == 1024.0  # 900 + 124 MiB, the unrelated process and launchd excluded
    assert delta == 1024.0


def test_rss_monitor_tracks_ollama_server_delta():
    from engines.base import RssMonitor

    idle = [(1, 0, 10, "launchd"), (50, 1, 100 * 1024, "/usr/local/bin/ollama"),
            (60, 1, 70 * 1024, "/Applications/Ollama.app/Contents/MacOS/Ollama")]
    busy = [(1, 0, 10, "launchd"), (50, 1, 150 * 1024, "/usr/local/bin/ollama"),
            (51, 50, 3000 * 1024, "/usr/local/bin/ollama"),  # model runner child of the server
            (60, 1, 70 * 1024, "/Applications/Ollama.app/Contents/MacOS/Ollama"),
            (100, 1, 40 * 1024, "python")]
    table_fn = _sampler([_ps(idle), _ps(busy)])
    baseline = RssMonitor.sample_ollama_mb(table_fn=lambda: _ps(idle))
    assert baseline == 170.0  # server + menu-bar app, both named ollama
    mon = RssMonitor(root_pid_fn=lambda: 100, track_ollama=True, interval=0.001, table_fn=table_fn)
    mon.start(baseline_mb=baseline)
    _wait_samples(mon)
    peak, base, delta = mon.stop()
    assert base == 170.0
    assert peak == 150.0 + 3000.0 + 70.0 + 40.0
    assert delta == peak - 170.0


def test_rss_monitor_reports_none_when_runner_never_seen():
    from engines.base import RssMonitor

    mon = RssMonitor(root_pid_fn=lambda: None, interval=0.001, table_fn=lambda: _ps([(1, 0, 10, "launchd")]))
    mon.start()
    _wait_samples(mon, n=3)
    assert mon.stop() == (None, None, None)


def test_rss_monitor_survives_missing_ps():
    from engines.base import RssMonitor

    mon = RssMonitor(root_pid_fn=lambda: 100, interval=0.001, table_fn=lambda: None)
    mon.start()
    assert mon.stop() == (None, None, None)


def test_mem_kind_selection():
    from engines.base import select_mem_kind

    assert select_mem_kind("win32", nvidia_smi_present=True) == "cuda-vram"
    assert select_mem_kind("linux", nvidia_smi_present=True) == "cuda-vram"
    assert select_mem_kind("darwin", nvidia_smi_present=False) == "unified-rss"
    assert select_mem_kind("linux", nvidia_smi_present=False) is None


def test_engine_summary_carries_mem_fields():
    from engines.base import DocRunResult, EngineRunResult

    def _doc(slug, delta, kind):
        return DocRunResult(
            slug=slug, specialty="math", is_synthetic=False, synthetic_dpi=None, pages_processed=1,
            wall_sec=1.0, s_per_page=1.0, is_cold=False, peak_vram_mb=None, baseline_vram_mb=None,
            peak_vram_delta_mb=None, exit_status=0, timed_out=False, empty_output=False,
            chars_extracted=100, peak_mem_delta_mb=delta, mem_kind=kind,
        )

    eng = EngineRunResult(engine_id="docling", display="Docling", family="docling",
                          docs=[_doc("a", 812.4, "unified-rss"), _doc("b", 1500.06, "unified-rss")])
    summary = eng.to_dict()["summary"]
    assert summary["peak_mem_delta_mb"] == 1500.1
    assert summary["mem_kind"] == "unified-rss"
    assert summary["peak_vram_delta_mb"] is None


def _unified_run():
    return {
        "run_id": "m4-smoke",
        "timestamp_utc": "2026-12-11T00:00:00Z",
        "offline_mode": True,
        "hardware": {"gpu": None, "vram_total_mb": None, "chip": "Apple M4", "total_memory_gb": 24.0,
                     "os_version": "macOS 27.2", "platform": "darwin", "machine": "arm64"},
        "engines": [{
            "engine_id": "docling", "display": "Docling Standard", "family": "docling",
            "backend": "docling-standard-mps", "version": "2", "references_only": False,
            "device_requested": "mps", "device": "mps", "offline_env": {}, "notes": "",
            "summary": {"attempted_docs": 1, "skipped_docs": 0, "total_pages": 2, "total_wall_sec": 4.0,
                        "cold_sec": 4.0, "cold_s_per_page": 2.0, "warm_median_s_per_page": None,
                        "warm_mean_s_per_page": None, "peak_vram_delta_mb": None, "peak_vram_raw_mb": None,
                        "peak_mem_delta_mb": 812.4, "mem_kind": "unified-rss", "fail_empty_rate": 0.0},
            "docs": [],
        }],
    }


def test_report_labels_unified_memory_and_apple_hardware():
    from scoring.report import aggregate_scores, render_markdown_report

    doc_scores = {"docling": [{"slug": "math-01", "specialty": "math", "is_synthetic": False, "skipped": False,
                               "failed_or_empty": False, "text_sim": 0.9, "check_total": 1, "check_passed": 1,
                               "check_pass_rate": 1.0}]}
    scores = aggregate_scores(_unified_run(), doc_scores)
    sv = scores["leaderboard"][0]["speed_vram"]
    assert sv["peak_mem_delta_mb"] == 812.4
    assert sv["mem_kind"] == "unified-rss"
    assert scores["leaderboard"][0]["device"] == "mps"
    md = render_markdown_report(scores)
    assert "Apple M4" in md and "24 GB unified memory" in md
    assert "+812 MB (RSS)" in md
    assert "Peak Mem Δ" in md and "Peak VRAM Δ" not in md
    assert "not comparable" in md


# ---- hardware detection -----------------------------------------------------

def test_hardware_info_on_apple_silicon_without_identity():
    import getpass
    import json
    import platform as _platform

    from engines.base import query_hardware_info

    sysctl = {"machdep.cpu.brand_string": "Apple M4", "hw.memsize": "25769803776"}
    hw = query_hardware_info(
        sys_platform="darwin",
        machine="arm64",
        sysctl_fn=sysctl.get,
        mac_version="27.2",
        gpu_info_fn=lambda: {"gpu": None, "vram_total_mb": None},
    )
    assert hw["chip"] == "Apple M4"
    assert hw["total_memory_gb"] == 24.0
    assert hw["os_version"] == "macOS 27.2"
    assert hw["platform"] == "darwin" and hw["machine"] == "arm64"
    assert hw["gpu"] is None and hw["vram_total_mb"] is None
    blob = json.dumps(hw).lower()
    assert not {"hostname", "node", "user", "username"} & set(hw)
    for ident in (_platform.node(), getpass.getuser()):
        if ident and len(ident) > 2:
            assert ident.lower() not in blob


def test_hardware_info_keeps_cuda_fields_and_tolerates_missing_sysctl():
    from engines.base import query_hardware_info

    hw = query_hardware_info(
        sys_platform="darwin",
        machine="arm64",
        sysctl_fn=lambda _key: None,
        mac_version="",
        gpu_info_fn=lambda: {"gpu": "RTX 5090", "vram_total_mb": 32607.0},
    )
    assert hw["gpu"] == "RTX 5090" and hw["vram_total_mb"] == 32607.0
    assert hw["chip"] is None and hw["total_memory_gb"] is None


# ---- granite backend selection ----------------------------------------------

@pytest.mark.parametrize(
    "requested, plat, machine, mlx_ok, expected",
    [
        ("auto", "darwin", "arm64", True, "mlx"),
        ("auto", "darwin", "arm64", False, "transformers"),
        ("auto", "darwin", "x86_64", True, "transformers"),
        ("auto", "linux", "x86_64", True, "transformers"),
        ("auto", "win32", "AMD64", False, "transformers"),
        ("transformers", "darwin", "arm64", True, "transformers"),
        ("mlx", "darwin", "arm64", True, "mlx"),
    ],
)
def test_select_granite_backend(requested, plat, machine, mlx_ok, expected):
    from runners.granite_docling_runner import select_granite_backend

    assert select_granite_backend(requested, plat, machine, mlx_importable=mlx_ok) == expected


@pytest.mark.parametrize("plat, machine, mlx_ok", [("darwin", "arm64", False), ("linux", "x86_64", True)])
def test_explicit_mlx_fails_loudly_when_unavailable(plat, machine, mlx_ok):
    from runners.granite_docling_runner import select_granite_backend

    with pytest.raises(ValueError, match="mlx"):
        select_granite_backend("mlx", plat, machine, mlx_importable=mlx_ok)


def test_mlx_repo_mapping():
    from runners.granite_docling_runner import mlx_repo_for

    assert mlx_repo_for("ibm-granite/granite-docling-v2-2b") == "ibm-granite/granite-docling-v2-2b-mlx"
    assert mlx_repo_for("ibm-granite/granite-docling-258M") == "ibm-granite/granite-docling-258M-mlx"
    assert mlx_repo_for("ibm-granite/granite-docling-v2-2b-mlx") == "ibm-granite/granite-docling-v2-2b-mlx"
    assert mlx_repo_for("org/custom-granite") == "org/custom-granite"


def test_granite_backend_flag_reaches_runner(tmp_path):
    ns = ocr_bench.build_parser().parse_args(["run"])
    assert ns.granite_backend == "auto"
    ns = ocr_bench.build_parser().parse_args(["run", "--granite-backend", "mlx"])
    assert ns.granite_backend == "mlx"
    for engine_id in ("granite-docling", "granite-docling-258m"):
        cfg = _cfg(tmp_path, device="mps", granite_backend="transformers")
        assert _argv_value(_worker_argv(engine_id, cfg), "--backend") == "transformers"
        assert _argv_value(_runner_argv(engine_id, cfg, tmp_path), "--backend") == "transformers"
    assert _argv_value(_worker_argv("granite-docling", _cfg(tmp_path)), "--backend") == "auto"


# ---- MinerU per-page --------------------------------------------------------

_MINERU2_HELP = """Usage: mineru [OPTIONS]
  -p, --path PATH          local filepath or directory. support pdf, png, jpg, jpeg files
  -o, --output PATH        output local directory
  -b, --backend [pipeline|vlm-transformers|vlm-sglang-engine|vlm-sglang-client]
  -s, --start INTEGER      The starting page for PDF parsing, beginning from 0.
  -e, --end INTEGER        The ending page for PDF parsing, beginning from 0.
  -d, --device TEXT        Device mode for model inference, e.g., "cpu", "cuda", "mps".
"""


def test_mineru_page_range_probe():
    from runners.mineru_runner import cli_supports_page_range

    assert cli_supports_page_range(_MINERU2_HELP) is True
    assert cli_supports_page_range("Usage: mineru [OPTIONS]\n  -p, --path PATH\n  -o, --output PATH\n") is False
    assert cli_supports_page_range("") is False


def _fake_mineru(tmp_path: Path) -> Path:
    exe = tmp_path / "bin" / "mineru"
    exe.parent.mkdir(parents=True)
    exe.write_text(
        f"#!{sys.executable}\n"
        "import argparse, pathlib, sys\n"
        f"HELP = {_MINERU2_HELP!r}\n"
        "if '--help' in sys.argv:\n"
        "    print(HELP); sys.exit(0)\n"
        "ap = argparse.ArgumentParser()\n"
        "for f in ('-p', '-o', '-b', '-d', '--source'): ap.add_argument(f)\n"
        "ap.add_argument('--start', type=int); ap.add_argument('--end', type=int)\n"
        "a = ap.parse_args()\n"
        "assert a.start == a.end, 'one page per call'\n"
        "stem = pathlib.Path(a.p).stem\n"
        "out = pathlib.Path(a.o) / stem / 'auto'\n"
        "out.mkdir(parents=True)\n"
        "(out / f'{stem}.md').write_text(f'page {a.start} via {a.d}', encoding='utf-8')\n",
        encoding="utf-8",
    )
    exe.chmod(0o755)
    return exe


@pytest.mark.skipif(sys.platform == "win32", reason="fake CLI uses a POSIX shebang")
def test_mineru_per_page_runs_cli_once_per_page(tmp_path):
    from runners.mineru_runner import probe_help, run_per_page

    exe = _fake_mineru(tmp_path)
    assert "--start" in probe_help(exe)
    pdf = tmp_path / "doc.pdf"
    pdf.write_bytes(b"%PDF-1.4 stub")
    pages = run_per_page(
        exe, str(pdf), 3, tmp_path / "out", backend="pipeline", device="mps", offline=True, timeout_sec=60
    )
    assert pages == ["page 0 via mps", "page 1 via mps", "page 2 via mps"]


def test_mineru_per_page_flag_reaches_runner(tmp_path):
    assert "--per-page" not in _runner_argv("mineru", _cfg(tmp_path), tmp_path)
    assert "--per-page" in _runner_argv("mineru", _cfg(tmp_path, mineru_per_page=True), tmp_path)
    assert ocr_bench.build_parser().parse_args(["run", "--mineru-per-page"]).mineru_per_page is True


# ---- setup_venvs.sh ---------------------------------------------------------

def _setup(*args, venvs="/x/venvs"):
    import os
    import shutil
    import subprocess

    bash = shutil.which("bash")
    if not bash or sys.platform == "win32":
        pytest.skip("bash not available")
    env = {k: v for k, v in os.environ.items() if not k.startswith("OCR_BENCH_")}
    env["OCR_BENCH_VENVS"] = venvs
    return subprocess.run(
        [bash, str(ROOT / "scripts" / "setup_venvs.sh"), "--dry-run", *args],
        capture_output=True, text=True, env=env, timeout=60,
    )


def test_setup_script_dedupes_aliases_and_uses_venv_root():
    proc = _setup("--engines", "core,granite-docling,docling,deepseek-ocr,grobid")
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout
    assert out.count("setup core: ok") == 1
    assert out.count("setup docling: ok") == 1
    assert "uv venv /x/venvs/core --python 3.12" in out
    assert "-e " in out and "[dev]" in out  # core installs the repo editable with pytest
    import platform as _platform

    if sys.platform == "darwin" and _platform.machine() == "arm64":
        assert "mlx-vlm" in out
        assert "download.pytorch.org" not in out


def test_setup_script_continues_past_unknown_engine_and_exits_nonzero():
    proc = _setup("--engines", "nope,pymupdf4llm,alsonope")
    assert proc.returncode == 2
    assert "setup nope: FAILED (unknown engine)" in proc.stdout
    assert "setup pymupdf4llm: ok" in proc.stdout
    assert "setup alsonope: FAILED (unknown engine)" in proc.stdout


def test_setup_script_rejects_unknown_flags():
    assert _setup("--bogus").returncode == 64
    assert _setup("--engines").returncode == 64
    help_proc = _setup("--help")
    assert help_proc.returncode == 0 and "--engines" in help_proc.stdout
