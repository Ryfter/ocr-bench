"""Unit tests for ocr-bench core metrics, checks, TEDS-lite, worker/timeout contracts, and reporting."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import ocr_bench
from engines import ENGINES
from engines.base import (
    DocRunResult,
    DocSpec,
    EngineRunResult,
    PersistentWorker,
    RunConfig,
    VramMonitor,
    build_engine_env,
    extract_json_object,
    parse_page_range,
    run_json_subprocess,
    sanitize_paths,
)
from scoring.judge import _parse_judge_json, judge_doc
from scoring.metrics import (
    compute_cer,
    compute_math_check_sim,
    compute_ned,
    compute_reference_score,
    compute_teds_lite,
    compute_wer,
    evaluate_checks,
    normalize_latex,
    parse_tables,
)
from scoring.report import aggregate_scores, compute_weighted_score, format_total_wall_sec, render_markdown_report


def test_parse_page_range():
    assert parse_page_range("1-5", 10) == [0, 1, 2, 3, 4]
    assert parse_page_range("1-3,8,10-15", 10) == [0, 1, 2, 7, 9]


def test_extract_json_object_tolerant_of_prefix_and_suffix():
    raw = "some stray warning\n{\"ok\": true, \"pages\": 3}\ntrailing native log\n"
    assert extract_json_object(raw) == {"ok": True, "pages": 3}


def test_vram_monitor_subtracts_pre_run_baseline():
    samples = iter([1400.0, 1500.0, 2450.0, 1800.0])
    mon = VramMonitor(interval=0.01, query_fn=lambda: next(samples, 1800.0))
    # Explicit pre-run idle baseline (e.g., sampled before worker launch)
    mon.start(baseline_mb=1000.0)
    time.sleep(0.05)
    peak, base, delta = mon.stop()
    assert base == 1000.0
    assert peak == 2450.0
    assert delta == 1450.0


def test_text_metrics_exact_and_edits():
    assert compute_ned("# Hello **World**", "Hello World") == 0.0
    assert compute_cer("abc", "abc") == 0.0
    # Empty reference with non-empty prediction follows d_c(h, r) / max(|r|, 1)
    assert compute_cer("abcd", "") == 4.0
    assert compute_wer("the quick fox", "the quick brown fox") == pytest.approx(0.25, abs=1e-3)
    assert 0.0 < compute_ned("hello wrld", "hello world") < 0.25


def test_zero_attempted_docs_cannot_score_or_rank():
    empty_eng = EngineRunResult(engine_id="marker", display="Marker", family="marker", notes="SKIPPED: missing venv")
    assert empty_eng.fail_empty_rate is None
    assert empty_eng.warm_median_s_per_page is None
    assert empty_eng.warm_mean_s_per_page is None

    fake_run = {
        "run_id": "empty-vs-real",
        "timestamp_utc": "2026-01-01T00:00:00Z",
        "offline_mode": True,
        "hardware": {"gpu": "Test GPU", "vram_total_mb": 32000.0},
        "engines": [
            empty_eng.to_dict(),
            {
                "engine_id": "pymupdf4llm",
                "display": "PyMuPDF4LLM",
                "backend": "pymupdf4llm-cpu",
                "version": "1.0",
                "references_only": False,
                "offline_env": {"HF_HUB_OFFLINE": "1"},
                "notes": "",
                "summary": {
                    "attempted_docs": 1,
                    "skipped_docs": 0,
                    "total_pages": 2,
                    "total_wall_sec": 1.0,
                    "cold_sec": 1.0,
                    "cold_s_per_page": 0.5,
                    "warm_median_s_per_page": None,
                    "warm_mean_s_per_page": None,
                    "peak_vram_delta_mb": 0.0,
                    "peak_vram_raw_mb": 500.0,
                    "fail_empty_rate": 0.0,
                },
                "docs": [],
            },
        ],
    }
    doc_scores = {
        "marker": [],
        "pymupdf4llm": [
            {
                "slug": "math-05",
                "specialty": "math",
                "is_synthetic": False,
                "skipped": False,
                "failed_or_empty": False,
                "text_sim": 0.80,
                "cer": 0.20,
                "check_total": 5,
                "check_passed": 4,
                "check_pass_rate": 0.80,
                "math_score": 0.70,
            }
        ],
    }
    scores = aggregate_scores(fake_run, doc_scores)
    by_id = {r["engine_id"]: r for r in scores["leaderboard"]}
    assert by_id["marker"]["overall_score"] is None
    assert by_id["marker"]["components"]["reliability"] is None
    assert by_id["marker"]["not_run"] is True
    assert scores["leaderboard"][0]["engine_id"] == "pymupdf4llm"

    md = render_markdown_report(scores)
    # Marker must be omitted from Section 1 ranked table rows and listed in the omitted note
    sec1 = md.split("## 2.")[0]
    assert "| 1 | **PyMuPDF4LLM**" in sec1
    assert "| 2 |" not in sec1
    assert "Omitted from ranked table" in sec1


def test_default_venvs_matches_setup_script(monkeypatch):
    monkeypatch.delenv("OCR_BENCH_VENVS", raising=False)
    monkeypatch.delenv("OCR_BENCH_TMP", raising=False)
    ap = ocr_bench.build_parser()
    ns = ap.parse_args(["run"])
    resolved_venvs = Path(ns.venvs) if ns.venvs else (Path(ns.tmp) / "venvs")
    assert resolved_venvs == Path("tmp/venvs")


def test_warm_latency_never_falls_back_to_cold():
    def _doc(slug: str, is_cold: bool, s_per_page: float, rc: int = 0) -> DocRunResult:
        return DocRunResult(
            slug=slug,
            specialty="math",
            is_synthetic=False,
            synthetic_dpi=None,
            pages_processed=2,
            wall_sec=s_per_page * 2,
            s_per_page=s_per_page,
            is_cold=is_cold,
            peak_vram_mb=None,
            baseline_vram_mb=None,
            peak_vram_delta_mb=None,
            exit_status=rc,
            timed_out=False,
            empty_output=False,
            chars_extracted=100,
        )

    only_cold = EngineRunResult(engine_id="e", display="E", family="e", docs=[_doc("d1", True, 9.5, 0)])
    assert only_cold.cold_s_per_page == 9.5
    assert only_cold.warm_median_s_per_page is None
    assert only_cold.warm_mean_s_per_page is None

    cold_plus_failed_warm = EngineRunResult(
        engine_id="e", display="E", family="e",
        docs=[_doc("d1", True, 10.0, 0), _doc("d2", False, 2.0, 1)],
    )
    assert cold_plus_failed_warm.warm_median_s_per_page is None
    assert cold_plus_failed_warm.warm_mean_s_per_page is None

    cold_plus_ok_warm = EngineRunResult(
        engine_id="e", display="E", family="e",
        docs=[_doc("d1", True, 10.0, 0), _doc("d2", False, 1.5, 0), _doc("d3", False, 2.5, 0)],
    )
    assert cold_plus_ok_warm.warm_median_s_per_page == 2.0
    assert cold_plus_ok_warm.warm_mean_s_per_page == 2.0


def test_persistent_worker_reuses_model_and_isolates_fd1(tmp_path):
    worker_script = tmp_path / "dummy_worker.py"
    worker_script.write_text(
        "import argparse, os, sys\n"
        f"sys.path.insert(0, {str(ROOT)!r})\n"
        "from runners._common import run_worker_or_oneshot, write_markdown\n"
        "ap = argparse.ArgumentParser()\n"
        "ap.add_argument('--worker', action='store_true')\n"
        "ap.add_argument('--pdf', default=None)\n"
        "ap.add_argument('--out', default=None)\n"
        "args = ap.parse_args()\n"
        "state = {'loads': 0}\n"
        "def convert(pdf, out, timeout):\n"
        "    if state['loads'] == 0:\n"
        "        state['loads'] += 1\n"
        "    # Simulate noisy C++ library writing directly to OS fd 1!\n"
        "    os.write(1, b'NATIVE_C_NOISE_TO_FD1\\n')\n"
        "    chars = write_markdown(out, f'page1 of {pdf}', pages=[f'page1 of {pdf}'])\n"
        "    return {'ok': True, 'pages': 1, 'chars': chars, 'metadata': {'loads': state['loads']}}\n"
        "run_worker_or_oneshot(args, convert)\n",
        encoding="utf-8",
    )
    env, _ = build_engine_env(tmp_path / "bench_tmp", offline=True)
    worker = PersistentWorker([sys.executable, str(worker_script), "--worker"], env=env)
    try:
        p1, rc1, to1, err1 = worker.call({"pdf": "a.pdf", "out": str(tmp_path / "a.md")}, timeout_sec=15)
        p2, rc2, to2, err2 = worker.call({"pdf": "b.pdf", "out": str(tmp_path / "b.md")}, timeout_sec=15)
        assert rc1 == 0 and not to1 and err1 == ""
        assert rc2 == 0 and not to2 and err2 == ""
        assert p1["metadata"]["loads"] == 1
        assert p2["metadata"]["loads"] == 1
        assert (tmp_path / "a.pages.json").is_file()
    finally:
        worker.close()


def test_timeout_kills_grandchild_process_tree(tmp_path):
    pid_file = tmp_path / "grandchild.pid"
    parent_script = tmp_path / "spawn_sleeper.py"
    parent_script.write_text(
        "import subprocess, sys, time\n"
        "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
        f"open({str(pid_file)!r}, 'w').write(str(child.pid))\n"
        "time.sleep(60)\n",
        encoding="utf-8",
    )
    env, _ = build_engine_env(tmp_path / "bench_tmp", offline=True)
    payload, rc, timed_out, _ = run_json_subprocess(
        [sys.executable, str(parent_script)],
        env=env,
        timeout_sec=1,
    )
    assert timed_out is True
    assert rc == -1
    assert payload is None
    assert pid_file.is_file()
    grandchild_pid = int(pid_file.read_text().strip())
    # Give OS a moment to reap
    time.sleep(0.3)
    if sys.platform != "win32":
        with pytest.raises(ProcessLookupError):
            os.kill(grandchild_pid, 0)
    else:
        import ctypes
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, grandchild_pid)
        if h:
            code = ctypes.c_ulong()
            k32.GetExitCodeProcess(h, ctypes.byref(code))
            k32.CloseHandle(h)
            assert code.value != STILL_ACTIVE, f"grandchild PID {grandchild_pid} still alive after timeout"


def test_build_engine_env_allowlists_and_sets_tmp(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_TOKEN", "secret-value")
    monkeypatch.setenv("OPENAI_API_KEY", "sk_test_not_a_real_key")
    env, offline_vars = build_engine_env(tmp_path / "my_tmp", offline=True)
    assert "HF_TOKEN" not in env
    assert "OPENAI_API_KEY" not in env
    assert env["HF_HUB_OFFLINE"] == "1"
    assert env["MINERU_MODEL_SOURCE"] == "local"
    assert env["OCR_BENCH_OFFLINE"] == "1"
    assert offline_vars["HF_HUB_OFFLINE"] == "1"
    expected_scratch = str((tmp_path / "my_tmp").resolve() / "scratch")
    assert env["TMP"] == expected_scratch
    assert env["TEMP"] == expected_scratch
    assert env["TMPDIR"] == expected_scratch
    assert env["USERNAME"] == "ocrbench"
    assert env["TORCHINDUCTOR_CACHE_DIR"] == str((tmp_path / "my_tmp").resolve() / "caches" / "torchinductor")
    assert env["MINERU_HOME"] == str((tmp_path / "my_tmp").resolve() / "caches" / "mineru")
    assert env["PADDLE_PDX_CACHE_HOME"] == str((tmp_path / "my_tmp").resolve() / "home" / ".paddlex")


def test_evaluate_checks_page_scoped_same_row_and_empty_zero():
    pages = [
        "# Page One\n\nAlpha sentence appears only on page one.\n\n| Region | Revenue |\n|---|---|\n| North America | $42.5M |\n| Europe | $18.0M |\n",
        "# Page Two\n\nBeta sentence appears on page two.\n\nThe loss is $L(\\theta) = \\sum_{i=1}^{n} (y_i - \\hat{y}_i)^2$.\n\nGamma conclusion follows.\n",
    ]
    full_md = "\n\n".join(pages)
    checks = [
        # Page 1 hit must NOT satisfy a page 2 check
        {"id": "c_wrong_page", "type": "present", "page": 2, "text": "Alpha sentence appears only on page one."},
        # Same-row table cell passes; cross-row fails
        {"id": "c_same_row", "type": "table_cell", "page": 1, "header_or_row": "North America", "cell": "$42.5M"},
        {"id": "c_cross_row", "type": "table_cell", "page": 1, "header_or_row": "North America", "cell": "$18.0M"},
        # Order & math on page 2
        {"id": "c_order", "type": "order", "page": 2, "before": "Beta sentence appears on page two.", "after": "Gamma conclusion follows."},
        {"id": "c_math", "type": "math", "page": 2, "latex": r"L(\theta) = \sum_{i=1}^{n} (y_i - \hat{y}_i)^2"},
        # Absent on page 2
        {"id": "c_absent", "type": "absent", "page": 2, "text": "CONFIDENTIAL DRAFT"},
    ]
    res = evaluate_checks(full_md, checks, page_texts=pages)
    det = {d["id"]: d["passed"] for d in res["details"]}
    assert det["c_wrong_page"] is False
    assert det["c_same_row"] is True
    assert det["c_cross_row"] is False
    assert det["c_order"] is True
    assert det["c_math"] is True
    assert det["c_absent"] is True
    assert res["passed"] == 4 and res["total"] == 6

    # On failed_or_empty, even absent checks MUST fail (check_pass_rate == 0.0)
    empty_res = evaluate_checks("", checks, page_texts=["", ""], failed_or_empty=True)
    assert empty_res["passed"] == 0
    assert empty_res["pass_rate"] == 0.0
    assert empty_res["math_score"] == 0.0


def test_sci01_checks_can_all_pass_together():
    sci01_checks = [
        json.loads(ln)
        for ln in (ROOT / "checks" / "sci-01.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    clean_page6 = (
        "Replicability is crucial in the production of knowledge as it allows for the "
        "verification and validation of research findings by other scientists.\n\n"
        "aging BERT-based models have demonstrated robustness in evaluating text generation "
        "tasks, including summarization and translation.\n\n"
        "Below is a summary of the advantages and limitations of the BERTScore and LLM-based metrics.\n"
    )
    pages = ["p1", "p2", "p3", "p4", "p5", clean_page6]
    res = evaluate_checks(clean_page6, sci01_checks, page_texts=pages)
    assert res["pass_rate"] == 1.0
    assert res["passed"] == res["total"]


def test_math_latex_preserves_braces_and_restricts_to_math_spans():
    assert normalize_latex(r"\frac{12}{3}") != normalize_latex(r"\frac{1}{23}")
    assert normalize_latex(r"x^{2} + y_{i}") == normalize_latex(r"x^2 + y_i")

    ok_wrong, sim_wrong = compute_math_check_sim(r"We have $\frac{1}{23}$ here.", r"\frac{12}{3}")
    assert ok_wrong is False
    assert sim_wrong < 0.80

    ok_right, sim_right = compute_math_check_sim(r"We have $$\frac{12}{3}$$ here.", r"\frac{12}{3}")
    assert ok_right is True
    assert sim_right == 1.0

    # Plain prose without math delimiters must NOT pass a math check
    ok_prose, sim_prose = compute_math_check_sim(r"Here is plain text x = y + z with no math spans.", r"x = y + z")
    assert ok_prose is False
    assert sim_prose == 0.0


def test_teds_lite_one_to_one_and_span_attributes():
    gt = parse_tables("| ColA | ColB |\n|---|---|\n| 10 | 20 |\n| 30 | 40 |")
    pred_html = "<table><tr><th>ColA</th><th>ColB</th></tr><tr><td>10</td><td>20</td></tr><tr><td>30</td><td>40</td></tr></table>"
    teds, teds_s = compute_teds_lite(pred_html, gt)
    assert teds == 1.0
    assert teds_s == 1.0

    # 3 identical GT tables vs 1 predicted table -> 1-to-1 matching gives 1/3, NOT 1.0
    t_multi, ts_multi = compute_teds_lite(pred_html, [gt[0], gt[0], gt[0]])
    assert t_multi == pytest.approx(1.0 / 3.0, abs=1e-3)
    assert ts_multi == pytest.approx(1.0 / 3.0, abs=1e-3)

    # colspan mismatch must penalize both TEDS and TEDS-S
    gt_span = '<table><tr><td colspan="2">Header</td></tr><tr><td>10</td><td>20</td></tr></table>'
    pred_nospan = '<table><tr><td>Header</td></tr><tr><td>10</td><td>20</td></tr></table>'
    t_sp, ts_sp = compute_teds_lite(pred_nospan, [gt_span])
    assert t_sp < 1.0
    assert ts_sp < 1.0


def test_reference_scoring_strict_bibliography_and_same_entry():
    ref = (
        "## References\n"
        "[1] Vaswani, A. et al. Attention is All You Need. 2017.\n"
        "[2] Devlin, J. et al. BERT: Pre-training of Deep Bidirectional Transformers. 2019.\n"
    )
    # 1. Clean bibliography matches both
    pred_good = (
        "## References\n"
        "1. Vaswani et al. (2017) Attention is All You Need\n"
        "2. Devlin et al. (2019) BERT\n"
    )
    out_good = compute_reference_score(pred_good, ref)
    assert out_good["gt_ref_count"] == 2
    assert out_good["ref_score"] == 1.0

    # 2. Body prose with no bibliography section -> ref_score must be None!
    pred_no_bib = "In 2017 Vaswani introduced Transformers, and in 2019 Devlin introduced BERT."
    out_nobib = compute_reference_score(pred_no_bib, ref)
    assert out_nobib["ref_score"] is None
    assert out_nobib["pred_ref_count"] == 0

    # 3. Bibliography present, but surname and year are in DIFFERENT entries -> 0 anchor fidelity!
    pred_mismatched = (
        "## References\n"
        "1. Vaswani et al. (2024) Some Other Paper\n"
        "2. Smith et al. (2017) Another Paper\n"
    )
    out_mis = compute_reference_score(pred_mismatched, ref)
    assert out_mis["anchor_fidelity"] == 0.0
    assert out_mis["ref_score"] < 0.5


def test_science_specialty_uses_ref_score_and_pooled_checks():
    def _eng(eid: str) -> dict:
        return {
            "engine_id": eid,
            "display": eid,
            "backend": eid,
            "version": "1.0",
            "references_only": False,
            "offline_env": {"HF_HUB_OFFLINE": "0"},
            "notes": "",
            "summary": {
                "attempted_docs": 2,
                "skipped_docs": 0,
                "total_pages": 4,
                "total_wall_sec": 2.0,
                "fail_empty_rate": 0.0,
            },
            "docs": [],
        }

    run = {
        "run_id": "sci-ref-test",
        "timestamp_utc": "2026-01-01T00:00:00Z",
        "offline_mode": False,
        "hardware": {},
        "engines": [_eng("eng-a"), _eng("eng-b")],
    }
    doc_scores = {
        "eng-a": [
            {"slug": "sci-01", "specialty": "science", "is_synthetic": False, "skipped": False, "failed_or_empty": False,
             "text_sim": 0.8, "check_total": 2, "check_passed": 1, "check_pass_rate": 0.5, "ref_score": 1.0},
            {"slug": "sci-02", "specialty": "science", "is_synthetic": False, "skipped": False, "failed_or_empty": False,
             "text_sim": 0.8, "check_total": 4, "check_passed": 4, "check_pass_rate": 1.0, "ref_score": 1.0},
        ],
        "eng-b": [
            {"slug": "sci-01", "specialty": "science", "is_synthetic": False, "skipped": False, "failed_or_empty": False,
             "text_sim": 0.8, "check_total": 2, "check_passed": 1, "check_pass_rate": 0.5, "ref_score": 0.0},
            {"slug": "sci-02", "specialty": "science", "is_synthetic": False, "skipped": False, "failed_or_empty": False,
             "text_sim": 0.8, "check_total": 4, "check_passed": 4, "check_pass_rate": 1.0, "ref_score": 0.0},
        ],
    }
    scores = aggregate_scores(run, doc_scores)
    # Science specialty MUST differentiate ref_score 1.0 vs 0.0
    sci_scores = scores["specialty_winners"]["science"]["scores"]
    assert sci_scores["eng-a"] > sci_scores["eng-b"]
    # Pooled check pass rate: (1 + 4) / (2 + 4) = 5/6 = 0.8333 (not macro average 0.75)
    by_id = {r["engine_id"]: r for r in scores["leaderboard"]}
    assert by_id["eng-a"]["components"]["check_pass_rate"] == pytest.approx(5.0 / 6.0, abs=1e-3)

    # Report renders offline_mode=False with actual stored flags (NOT hardcoded HF_HUB_OFFLINE=1) and Section 7 appendix
    md = render_markdown_report(scores)
    assert "`False` (`HF_HUB_OFFLINE=0`)" in md
    assert "HF_HUB_OFFLINE=1" not in md
    assert "## 7. Per-Document Diagnostic Breakdown" in md
    assert "ocr-bench report --run results/" in md


def test_cli_overrides_reach_runner_argv(tmp_path):
    cfg = RunConfig(
        corpus_dir=tmp_path,
        results_dir=tmp_path,
        run_id="r",
        venvs_dir=tmp_path,
        tmp_dir=tmp_path,
        mineru_backend="vlm-transformers",
        granite_model="org/custom-granite",
        deepseek_model="custom-deepseek:v2",
    )
    doc = DocSpec(slug="math-01", pdf_path=tmp_path / "a.pdf", specialty="math")

    mineru = ENGINES["mineru"]
    m_args = mineru.build_runner_args(ocr_bench.CONTENDERS["mineru"], doc.pdf_path, tmp_path / "o.md", doc, cfg)
    assert "--backend" in m_args and m_args[m_args.index("--backend") + 1] == "vlm-transformers"
    assert mineru.effective_backend(ocr_bench.CONTENDERS["mineru"], cfg) == "mineru-vlm-transformers"

    granite = ENGINES["granite-docling"]
    g_args = granite.build_runner_args(ocr_bench.CONTENDERS["granite-docling"], doc.pdf_path, tmp_path / "o.md", doc, cfg)
    assert "--model" in g_args and g_args[g_args.index("--model") + 1] == "org/custom-granite"

    ds = ENGINES["deepseek-ocr"]
    d_args = ds.build_runner_args(ocr_bench.CONTENDERS["deepseek-ocr"], doc.pdf_path, tmp_path / "o.md", doc, cfg)
    assert "--model" in d_args and d_args[d_args.index("--model") + 1] == "custom-deepseek:v2"


def test_grobid_only_supports_science():
    grobid = ENGINES["grobid"]
    sci = DocSpec(slug="sci-01", pdf_path=Path("x.pdf"), specialty="science")
    fin = DocSpec(slug="fin-01", pdf_path=Path("y.pdf"), specialty="finance")
    synth = DocSpec(slug="synth-sci-150dpi", pdf_path=Path("z.pdf"), specialty="science", is_synthetic=True)
    assert grobid.supports_doc(sci) is True
    assert grobid.supports_doc(fin) is False
    assert grobid.supports_doc(synth) is False


def test_judge_short_circuit_failure_zero_and_no_rationale(monkeypatch):
    res_empty = judge_doc(
        pdf_path=Path("nonexistent.pdf"),
        md_text="",
        chars_extracted=0,
    )
    assert res_empty["norm_0_to_1"] == 0.0
    assert res_empty["source"] == "empty_output_zero"

    # Judge failure must return 0.0 (not None) so weight stays shared
    import scoring.judge as jmod
    monkeypatch.setattr(jmod, "judge_page_local_vlm", lambda **kw: (_ for _ in ()).throw(RuntimeError("HTTP 500")))
    res_fail = judge_doc(
        pdf_path=Path("nonexistent.pdf"),
        md_text="non-empty markdown content here for judge failure test",
        chars_extracted=60,
        page_indices=[2],
    )
    assert res_fail["norm_0_to_1"] == 0.0
    assert res_fail["judge_failed"] is True
    assert res_fail["pages_judged"] == [3]

    # Parsed judge JSON omits free-text rationale
    parsed = _parse_judge_json('{"reading_order": 4, "tables": null, "equations": null, "captions": 5, "cheatsheet_fidelity": 4, "rationale": "Quoted text"}')
    assert "rationale" not in parsed
    assert parsed["norm_0_to_1"] is not None


def test_sanitize_paths_strips_windows_and_posix_paths():
    win_sample = "\\".join(("C:", "Users", "alice", "docs", "secret.pdf"))
    posix_sample = "/".join(("", "Users", "alice", "tmp", "x.md"))
    raw = f"Failed reading {win_sample} and {posix_sample}"
    cleaned = sanitize_paths(raw)
    assert "alice" not in cleaned
    assert win_sample not in cleaned
    assert posix_sample not in cleaned


def test_shipped_checks_valid_and_within_200_chars():
    check_files = sorted((ROOT / "checks").glob("*.jsonl"))
    assert len(check_files) == 35
    seen_types = set()
    for p in check_files:
        for ln in p.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            obj = json.loads(ln)
            seen_types.add(obj["type"])
            def _check_len(v):
                if isinstance(v, str):
                    assert len(v) <= 200, f"String >200 chars in {p.name}: {obj['id']}"
                elif isinstance(v, list):
                    for x in v:
                        _check_len(x)
                elif isinstance(v, dict):
                    for x in v.values():
                        _check_len(x)
            _check_len(obj)
    assert {"present", "absent", "order", "table_cell", "table", "math"}.issubset(seen_types)


def test_references_only_missing_pages_do_not_earn_absent_credit():
    # A bibliography extract has no running header. Document scope would pass `absent`.
    # References-only output is not the document, so missing pages fail closed.
    md = "References\n\nSmith, A. (2020). A paper about widgets.\n"
    checks = [
        {"id": "late_absent", "type": "absent", "page": 3, "text": "CONFIDENTIAL DRAFT"},
        {"id": "late_present", "type": "present", "page": 3, "text": "The introduction states the claim."},
    ]
    pages = ocr_bench.pages_for_unit_checks(True, None, False, 6)
    res = evaluate_checks(md, checks, page_texts=pages, page_index_map={i: i - 1 for i in range(1, 7)})
    assert pages == [""] * 6
    assert res["passed"] == 0
    assert res["scope"] == "page"
    assert res["by_type_rates"]["absent"] == 0.0

    # A full-document engine with no page split still falls through to the whole document.
    assert ocr_bench.pages_for_unit_checks(False, None, False, 6) is None
    # An explicit document-scope run overrides the references-only guard.
    assert ocr_bench.pages_for_unit_checks(True, None, True, 6) is None


def test_evaluate_checks_without_page_split_uses_document_scope():
    # Regression (p4-full MinerU): no .pages.json and no page delimiters in the Markdown.
    # Page-scoped checks beyond page 1 used to see an empty string and fail, which zeroed
    # every `absent` check. They must be scored against the whole document instead.
    md = "Running Title\n\nAlpha opens the paper.\n\nBeta closes page three.\n"
    checks = [
        {"id": "p3_present", "type": "present", "page": 3, "text": "Beta closes page three."},
        {"id": "p3_absent", "type": "absent", "page": 3, "text": "CONFIDENTIAL DRAFT"},
        {"id": "p2_order", "type": "order", "page": 2, "before": "Alpha opens the paper.", "after": "Beta closes page three."},
    ]
    res = evaluate_checks(md, checks, page_texts=None, page_index_map={1: 0, 2: 1, 3: 2})
    assert res["passed"] == 3
    assert res["scope"] == "document"

    # A check whose page is outside the converted slice still gets no text.
    off_slice = [{"id": "p9", "type": "present", "page": 9, "text": "Alpha opens the paper."}]
    assert evaluate_checks(md, off_slice, page_index_map={1: 0, 2: 1, 3: 2})["passed"] == 0

    # With real page texts the scope stays per page.
    paged = evaluate_checks(md, checks, page_texts=["Alpha opens the paper.", "", "Beta closes page three."])
    assert paged["scope"] == "page"


def test_results_json_records_runner_resolved_mineru_backend(tmp_path):
    # Regression (p4-full audit): config.mineru_backend said "pipeline" while every MinerU
    # doc ran vlm-transformers, because the writer used `cfg.mineru_backend or "pipeline"`.
    cfg = RunConfig(corpus_dir=tmp_path, results_dir=tmp_path, run_id="r", venvs_dir=tmp_path, tmp_dir=tmp_path)
    mineru = {
        "engine_id": "mineru",
        "family": "mineru",
        "backend": "mineru-vlm-transformers",
        "docs": [{"slug": "math-01", "metadata": {"backend": "vlm-transformers", "tier": "standard"}}],
    }
    out = tmp_path / "results.json"
    ocr_bench._write_results_json(out, "r", cfg, "sha", 1, {}, [mineru])
    assert json.loads(out.read_text())["config"]["mineru_backend"] == "vlm-transformers"

    # Without a MinerU record, the configured value (or the contender default) is recorded.
    ocr_bench._write_results_json(out, "r", cfg, "sha", 1, {}, [])
    assert json.loads(out.read_text())["config"]["mineru_backend"] == "pipeline"


def test_score_reuses_stored_judge_results(tmp_path):
    prior = {
        "per_doc_scores": {
            "eng-a": [
                {"slug": "doc-1", "vlm_judge_norm": 0.75, "vlm_judge": {"norm_0_to_1": 0.75, "source": "local_vlm", "extra": None}},
                {"slug": "doc-2", "skipped": True},
            ]
        }
    }
    p = tmp_path / "scores.json"
    p.write_text(json.dumps(prior), encoding="utf-8")
    stored = ocr_bench.load_stored_judge_results(p)
    assert stored[("eng-a", "doc-1")]["vlm_judge_norm"] == 0.75
    assert stored[("eng-a", "doc-1")]["vlm_judge"]["source"] == "local_vlm"
    assert "extra" not in stored[("eng-a", "doc-1")]["vlm_judge"]
    assert ("eng-a", "doc-2") not in stored


def test_mineru_runner_splits_nested_content_list(tmp_path):
    from runners import mineru_runner

    nested = [
        [{"type": "text", "text": "Page one body"}],
        [{"type": "table", "table_body": "<table><tr><td>2</td></tr></table>"}],
    ]
    (tmp_path / "doc_content_list_v2.json").write_text(json.dumps(nested), encoding="utf-8")
    pages = mineru_runner._extract_pages(tmp_path, 2)
    assert pages == ["Page one body", "<table><tr><td>2</td></tr></table>"]


def test_format_total_wall_sec():
    assert format_total_wall_sec(None) == "—"
    assert format_total_wall_sec(-1) == "—"
    assert format_total_wall_sec(float("nan")) == "—"
    assert format_total_wall_sec(float("inf")) == "—"
    assert format_total_wall_sec(float("-inf")) == "—"
    assert format_total_wall_sec(0) == "0s"
    assert format_total_wall_sec(45) == "45s"
    assert format_total_wall_sec(106.472) == "1m 46s"
    assert format_total_wall_sec(706.982) == "11m 47s"
    assert format_total_wall_sec(9732.26) == "2h 42m"
    assert format_total_wall_sec(3600) == "1h"


def test_aggregate_scores_missing_total_wall_sec():
    run_results = {
        "run_id": "legacy",
        "engines": [{
            "engine_id": "e1",
            "display": "Engine",
            "backend": "b",
            "summary": {
                "attempted_docs": 1,
                "total_pages": 3,
                "fail_empty_rate": 0.0,
            },
        }],
    }
    doc_scores = {
        "e1": [{
            "slug": "d1",
            "specialty": "math",
            "is_synthetic": False,
            "skipped": False,
            "failed_or_empty": False,
            "check_total": 1,
            "check_passed": 1,
            "check_pass_rate": 1.0,
            "text_sim": 0.9,
        }],
    }
    scores = aggregate_scores(run_results, doc_scores)
    sv = scores["leaderboard"][0]["speed_vram"]
    assert sv["total_wall_sec"] is None
    assert "0s" not in render_markdown_report(scores).split("## 2.")[0]


def test_report_renders_total_wall_columns():
    run_results = {
        "run_id": "demo",
        "engines": [{
            "engine_id": "e1",
            "display": "Engine",
            "backend": "b",
            "summary": {
                "attempted_docs": 1,
                "total_pages": 10,
                "total_wall_sec": 706.982,
                "warm_median_s_per_page": 1.2,
                "fail_empty_rate": 0.0,
            },
        }],
    }
    doc_scores = {
        "e1": [{
            "slug": "d1",
            "specialty": "math",
            "is_synthetic": False,
            "skipped": False,
            "failed_or_empty": False,
            "check_total": 1,
            "check_passed": 1,
            "check_pass_rate": 1.0,
            "text_sim": 0.9,
        }],
    }
    md = render_markdown_report(aggregate_scores(run_results, doc_scores))
    assert "| Total Wall |" in md
    assert "11m 47s" in md


def test_report_flags_document_scoped_checks():
    def doc(slug, scope, failed=False):
        return {"slug": slug, "specialty": "math", "is_synthetic": False, "skipped": False,
                "failed_or_empty": failed, "check_total": 2, "check_passed": 1, "check_scope": scope}

    run_results = {"run_id": "r", "engines": [
        {"engine_id": "paged", "display": "Paged", "summary": {"attempted_docs": 2, "fail_empty_rate": 0.5}},
        {"engine_id": "whole", "display": "Whole", "summary": {"attempted_docs": 1, "fail_empty_rate": 0.0}},
    ]}
    scores = aggregate_scores(run_results, {
        # A failed doc has no page split; it must not make a paged engine look mixed.
        "paged": [doc("a", "page"), doc("b", "document", failed=True)],
        "whole": [doc("a", "document")],
    })
    by_id = {r["engine_id"]: r for r in scores["leaderboard"]}
    assert by_id["paged"]["check_scope"] == "page"
    assert by_id["whole"]["check_scope"] == "document"
    md = render_markdown_report(scores)
    assert "`whole`" in md.split("## 2.")[0].split("Check scope")[1]
    assert "`paged`" not in md.split("## 2.")[0].split("Check scope")[1]


def test_smoke_defaults_apply_only_when_requested():
    ap = ocr_bench.build_parser()
    normal = ap.parse_args(["run", "--corpus", "./corpus"])
    assert ocr_bench.apply_smoke_defaults(normal) is False
    assert normal.max_docs is None
    assert normal.no_synthetic is False

    smoke = ap.parse_args(["run", "--smoke", "--corpus", "./corpus"])
    assert ocr_bench.apply_smoke_defaults(smoke) is True
    assert smoke.max_docs == ocr_bench.SMOKE_MAX_DOCS
    assert smoke.engines == "pymupdf4llm,docling"
    assert smoke.no_synthetic is True

    custom = ap.parse_args(["run", "--smoke", "--engines", "marker", "--max-docs", "2", "--corpus", "./corpus"])
    ocr_bench.apply_smoke_defaults(custom)
    assert custom.max_docs == 2
    assert custom.engines == "marker"
