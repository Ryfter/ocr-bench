"""Evals registry, deterministic combined rebuild, and offline HTML report."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import ocr_bench

SPECIALTIES = ("math", "finance", "science", "business", "diagrams", "pictures")
HOSTILE = "</script><script>alert(1)</script>"


def _engine(eid: str, display: str, score: float, warm: float, *, synth_delta: float = -0.1, ref: float = 0.4) -> dict:
    return {
        "engine_id": eid,
        "display": display,
        "backend": "test",
        "version": "0",
        "references_only": False,
        "not_run": False,
        "overall_score": score,
        "active_weights": {},
        "components": {
            "check_pass_rate": 1.0,
            "synth_sim": 0.8,
            "text_sim": 0.9,
            "struct_math": 0.7,
            "vlm_judge_norm": 0.6,
            "reliability": 1.0,
        },
        "check_by_type": {},
        "check_scope": "page",
        "text_cer": 0.1,
        "teds_lite": 0.5,
        "math_score": score / 100.0,
        "ref_score": ref,
        "speed_vram": {
            "attempted_docs": 1,
            "total_pages": 1,
            "total_wall_sec": warm,
            "cold_sec": warm,
            "cold_s_per_page": warm,
            "warm_median_s_per_page": warm,
            "warm_mean_s_per_page": warm,
            "peak_vram_delta_mb": 10.0,
            "peak_vram_raw_mb": 12.0,
            "peak_mem_delta_mb": None,
            "mem_kind": None,
            "fail_empty_rate": 0.0,
        },
        "notes": "",
        "_synth_delta": synth_delta,
    }


def _scores(run_id: str, engines: list[dict]) -> dict:
    board = []
    per_doc = {}
    synth = []
    refs = []
    winners = {
        spec: {"winner": None, "winner_score": None, "scores": {}}
        for spec in SPECIALTIES
    }
    for eng in engines:
        row = {k: v for k, v in eng.items() if k != "_synth_delta"}
        board.append(row)
        eid = eng["engine_id"]
        per_doc[eid] = [{
            "slug": "math-01",
            "specialty": "math",
            "is_synthetic": False,
            "synthetic_dpi": None,
            "skipped": False,
            "failed_or_empty": False,
            "text_sim": 0.9,
            "cer": 0.1,
            "check_pass_rate": 1.0,
            "math_score": eng["math_score"],
            "teds_lite": 0.5,
            "ref_score": eng["ref_score"],
            "vlm_judge_norm": 0.6,
            "vlm_judge": {"rationale": "must-not-leak"},
        }]
        delta = eng["_synth_delta"]
        synth.append({
            "engine_id": eid,
            "display": eng["display"],
            "sim_150dpi": 0.9,
            "cer_150dpi": 0.1,
            "sim_96dpi": round(0.9 + delta, 4),
            "cer_96dpi": 0.2,
            "degradation_delta": delta,
        })
        refs.append({
            "engine_id": eid,
            "display": eng["display"],
            "references_only": False,
            "docs_scored": 1,
            "ref_score": eng["ref_score"],
            "count_recall": 0.5,
            "anchor_fidelity": 0.5,
        })
        for spec in SPECIALTIES:
            winners[spec]["scores"][eid] = eng["overall_score"]
    for spec in SPECIALTIES:
        scored = winners[spec]["scores"]
        winner = max(scored, key=lambda k: (scored[k], k))
        winners[spec]["winner"] = winner
        winners[spec]["winner_score"] = scored[winner]
    return {
        "schema_version": 1,
        "run_id": run_id,
        "timestamp_utc": "2020-01-01T00:00:00+00:00",
        "hardware": {"gpu": "Test"},
        "offline_mode": True,
        "offline_env": {},
        "base_weights": {},
        "leaderboard": board,
        "specialty_winners": winners,
        "synthetic_degradation": synth,
        "science_references": refs,
        "per_doc_scores": per_doc,
    }


def _write_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")


def _corpus(root: Path, snippets: dict[str, str]) -> None:
    docs = []
    checks = root / "checks"
    checks.mkdir(parents=True, exist_ok=True)
    for slug, text in snippets.items():
        line = {"id": f"{slug}-1", "type": "present", "page": 1, "text": text}
        (checks / f"{slug}.jsonl").write_text(json.dumps(line) + "\n", encoding="utf-8")
        docs.append({
            "slug": slug,
            "checks_relpath": f"checks/{slug}.jsonl",
            "specialty": "math",
            "is_synthetic": False,
        })
    _write_json(root / "corpus-manifest.json", {
        "schema_version": 1,
        "corpus_name": "ocr-bench-v1",
        "docs": docs,
        "synthetic_docs": [],
    })


def _run(root: Path, run_id: str, engines: list[dict]) -> Path:
    path = root / "results" / run_id / "scores.json"
    _write_json(path, _scores(run_id, engines))
    return path


def _payload(html: str) -> str:
    marker = 'id="report-data">'
    start = html.index(marker) + len(marker)
    end = html.index("</script>", start)
    return html[start:end]


def test_add_does_not_clobber_existing_eval_or_run_files(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    _corpus(tmp_path, {"math-01": "short snippet"})
    scores_path = _run(tmp_path, "run-a", [_engine("alpha", "Alpha", 10, 1.0), _engine("beta", "Beta", 20, 2.0)])
    before = scores_path.read_bytes()
    sheet = tmp_path / "results" / "run-a" / "SCORESHEET.md"
    sheet.write_text("keep\n", encoding="utf-8")

    rc = ocr_bench.main(["evals", "add", "--run", "results/run-a", "--target", "rtx-5090-32gb", "--label", "RTX 5090 32 GB"])
    assert rc == 0
    assert scores_path.read_bytes() == before
    assert sheet.read_text(encoding="utf-8") == "keep\n"
    registered = (tmp_path / "results" / "evals.json").read_bytes()
    reg = json.loads(registered)
    assert reg["schema_version"] == 1
    assert reg["evals"]["run-a"]["hardware_target"] == "rtx-5090-32gb"
    assert reg["evals"]["run-a"]["label"] == "RTX 5090 32 GB"
    assert reg["evals"]["run-a"]["run_dir"] == "results/run-a"
    assert reg["evals"]["run-a"]["corpus"] == {"name": "ocr-bench-v1", "version": "1"}
    assert reg["evals"]["run-a"]["engines"] == ["alpha", "beta"]
    assert "timestamp" not in json.dumps(reg)

    rc = ocr_bench.main(["evals", "add", "--run", "results/run-a", "--target", "other", "--label", "Other"])
    err = capsys.readouterr().err
    assert rc == 2
    assert "already" in err.lower()
    assert (tmp_path / "results" / "evals.json").read_bytes() == registered
    assert scores_path.read_bytes() == before


def test_update_replaces_only_named_engines(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _corpus(tmp_path, {"math-01": "short snippet"})
    _run(tmp_path, "run-a", [
        _engine("alpha", "Alpha", 10, 1.0, synth_delta=-0.1, ref=0.4),
        _engine("beta", "Beta", 20, 2.0, synth_delta=-0.2, ref=0.3),
    ])
    other_path = _run(tmp_path, "run-b", [_engine("gamma", "Gamma", 30, 3.0)])
    other_before = other_path.read_bytes()
    assert ocr_bench.main(["evals", "add", "--run", "results/run-a", "--target", "rtx-5090-32gb", "--label", "RTX 5090 32 GB"]) == 0
    assert ocr_bench.main(["evals", "add", "--run", "results/run-b", "--target", "apple-m4-24gb", "--label", "Apple M4 24 GB"]) == 0
    original = json.loads((tmp_path / "results" / "run-a" / "scores.json").read_text(encoding="utf-8"))
    beta_row = next(r for r in original["leaderboard"] if r["engine_id"] == "beta")
    beta_docs = original["per_doc_scores"]["beta"]
    beta_synth = next(r for r in original["synthetic_degradation"] if r["engine_id"] == "beta")
    beta_ref = next(r for r in original["science_references"] if r["engine_id"] == "beta")
    beta_math = original["specialty_winners"]["math"]["scores"]["beta"]

    fresh = _scores("elsewhere", [
        _engine("alpha", "Alpha Prime", 99, 9.0, synth_delta=-0.5, ref=0.9),
        _engine("beta", "Beta Should Stay", 1, 8.0, synth_delta=-0.9, ref=0.1),
        _engine("extra", "Extra", 50, 5.0),
    ])
    _write_json(tmp_path / "fresh-scores.json", fresh)

    rc = ocr_bench.main([
        "evals", "update", "--run", "results/run-a", "--engines", "alpha", "--from", "fresh-scores.json",
    ])
    assert rc == 0
    assert other_path.read_bytes() == other_before
    updated = json.loads((tmp_path / "results" / "run-a" / "scores.json").read_text(encoding="utf-8"))
    alpha = next(r for r in updated["leaderboard"] if r["engine_id"] == "alpha")
    beta = next(r for r in updated["leaderboard"] if r["engine_id"] == "beta")
    assert alpha["overall_score"] == 99
    assert alpha["display"] == "Alpha Prime"
    assert beta == beta_row
    assert updated["per_doc_scores"]["beta"] == beta_docs
    assert next(r for r in updated["synthetic_degradation"] if r["engine_id"] == "beta") == beta_synth
    assert next(r for r in updated["science_references"] if r["engine_id"] == "beta") == beta_ref
    assert updated["specialty_winners"]["math"]["scores"]["beta"] == beta_math
    assert updated["specialty_winners"]["math"]["scores"]["alpha"] == 99
    assert "extra" not in {r["engine_id"] for r in updated["leaderboard"]}
    reg = json.loads((tmp_path / "results" / "evals.json").read_text(encoding="utf-8"))
    assert reg["evals"]["run-b"]["hardware_target"] == "apple-m4-24gb"
    assert reg["evals"]["run-b"]["engines"] == ["gamma"]
    assert reg["evals"]["run-a"]["engines"] == ["alpha", "beta"] or set(reg["evals"]["run-a"]["engines"]) == {"alpha", "beta"}


def test_update_drops_sections_the_new_scores_omit(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _corpus(tmp_path, {"math-01": "short snippet"})
    _run(tmp_path, "run-a", [
        _engine("alpha", "Alpha", 90, 1.0),
        _engine("beta", "Beta", 20, 2.0),
    ])
    assert ocr_bench.main(["evals", "add", "--run", "results/run-a", "--target", "rtx-5090-32gb", "--label", "RTX 5090 32 GB"]) == 0
    fresh = _scores("elsewhere", [_engine("beta", "Beta", 20, 2.0)])
    fresh["leaderboard"].append({
        "engine_id": "alpha",
        "display": "Alpha",
        "backend": "test",
        "version": "0",
        "references_only": False,
        "not_run": True,
        "overall_score": None,
        "components": {},
        "check_scope": None,
        "speed_vram": {"warm_median_s_per_page": None, "fail_empty_rate": None},
        "notes": "not run",
    })
    _write_json(tmp_path / "fresh-scores.json", fresh)
    assert ocr_bench.main([
        "evals", "update", "--run", "results/run-a", "--engines", "alpha", "--from", "fresh-scores.json",
    ]) == 0
    updated = json.loads((tmp_path / "results" / "run-a" / "scores.json").read_text(encoding="utf-8"))
    alpha = next(row for row in updated["leaderboard"] if row["engine_id"] == "alpha")
    assert alpha["not_run"] is True
    assert alpha["overall_score"] is None
    math = updated["specialty_winners"]["math"]
    assert "alpha" not in math["scores"]
    assert math["winner"] == "beta"
    assert math["scores"]["beta"] == 20
    assert all(row["engine_id"] != "alpha" for row in updated["synthetic_degradation"])
    assert all(row["engine_id"] != "alpha" for row in updated["science_references"])
    assert updated["per_doc_scores"]["alpha"] == []
    beta = next(row for row in updated["leaderboard"] if row["engine_id"] == "beta")
    assert beta["overall_score"] == 20


def test_specialty_winner_tie_keeps_the_earlier_engine():
    from scoring.evals import _pick_winner

    winner, score = _pick_winner({"marker": 90.0, "granite-docling": 90.0})
    assert (winner, score) == ("marker", 90.0)


def test_rebuild_is_byte_identical_and_has_no_timestamp(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _corpus(tmp_path, {"math-01": "short snippet"})
    _run(tmp_path, "run-b", [_engine("gamma", "Gamma", 30, 3.0), _engine("alpha", "Alpha", 70, 1.5)])
    _run(tmp_path, "run-a", [_engine("beta", "Beta", 20, 2.0), _engine("alpha", "Alpha", 80, 4.0)])
    assert ocr_bench.main(["evals", "add", "--run", "results/run-a", "--target", "rtx-5090-32gb", "--label", "RTX 5090 32 GB"]) == 0
    assert ocr_bench.main(["evals", "add", "--run", "results/run-b", "--target", "apple-m4-24gb", "--label", "Apple M4 24 GB"]) == 0
    assert ocr_bench.main(["evals", "rebuild"]) == 0
    board = tmp_path / "results" / "combined" / "leaderboard.json"
    sheet = tmp_path / "results" / "combined" / "SCORESHEET.md"
    first_board = board.read_bytes()
    first_sheet = sheet.read_bytes()
    assert ocr_bench.main(["evals", "rebuild"]) == 0
    assert board.read_bytes() == first_board
    assert sheet.read_bytes() == first_sheet
    text = first_board.decode("utf-8") + first_sheet.decode("utf-8")
    assert "timestamp" not in text.lower()
    assert not re.search(r"\d{4}-\d{2}-\d{2}T", text)
    assert "-10.0 pts" in first_sheet.decode("utf-8")
    data = json.loads(first_board)
    targets = [row["hardware_target"] for row in data["rows"]]
    assert targets == sorted(targets)
    m4 = [row["engine_id"] for row in data["rows"] if row["hardware_target"] == "apple-m4-24gb"]
    assert m4[0] == "alpha"


def test_validate_catches_bad_snippet_and_missing_run(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    _corpus(tmp_path, {"math-01": "x" * 201})
    _write_json(tmp_path / "results" / "evals.json", {
        "schema_version": 1,
        "evals": {
            "ghost": {
                "hardware_target": "rtx-5090-32gb",
                "label": "RTX 5090 32 GB",
                "run_dir": "results/ghost",
                "engines": [],
                "corpus": {"name": "ocr-bench-v1", "version": "1"},
                "notes": "",
            }
        },
    })
    rc = ocr_bench.main(["evals", "validate"])
    err = capsys.readouterr().err
    assert rc == 1
    assert "200" in err
    assert "math-01" in err
    assert "results/ghost" in err
    assert "not exist" in err.lower() or "missing" in err.lower()


def test_html_has_no_http_assets_and_escapes_hostile_name():
    from scoring.html_report import render_interactive_html

    data = {
        "schema_version": 1,
        "targets": [{
            "eval_id": "t",
            "hardware_target": "rtx-5090-32gb",
            "label": "RTX 5090 32 GB",
            "run_dir": "results/t",
            "corpus": {"name": "ocr-bench-v1", "version": "1"},
            "notes": "",
        }],
        "specialties": ["math", "finance", "science", "business", "diagrams", "pictures", "degraded", "refs"],
        "rows": [{
            "eval_id": "t",
            "hardware_target": "rtx-5090-32gb",
            "label": "RTX 5090 32 GB",
            "run_dir": "results/t",
            "engine_id": "alpha",
            "display": HOSTILE,
            "backend": "test",
            "version": "0",
            "device": "",
            "references_only": False,
            "not_run": False,
            "overall_score": 10.0,
            "components": {},
            "check_scope": "page",
            "text_cer": 0.1,
            "teds_lite": None,
            "math_score": None,
            "ref_score": None,
            "warm_s_per_page": 1.5,
            "cold_s_per_page": 1.5,
            "peak_vram_delta_mb": None,
            "peak_mem_delta_mb": None,
            "mem_kind": None,
            "fail_empty_rate": 0.0,
            "specialty_scores": {spec: 10.0 for spec in SPECIALTIES},
            "degraded": None,
            "refs": None,
            "notes": HOSTILE,
            "docs": [{"slug": "math-01", "specialty": "math", "display": HOSTILE}],
        }],
        "comparisons": [],
        "hardware_winners": [],
        "cost_assumptions": {"pages_per_month": 1000, "cloud_usd_per_1000_pages": 2.0, "system_watts": 100.0, "usd_per_kwh": 0.1},
    }
    html = render_interactive_html(data)
    assert "estimateCosts" in html
    assert not re.search(r"https?://", html)
    assert "url(" not in html
    assert "innerHTML" not in html
    assert "insertAdjacentHTML" not in html
    assert "document.write" not in html
    assert len(re.findall(r"</script", html, flags=re.I)) == 2
    payload = _payload(html)
    assert "<" not in payload
    assert json.loads(payload)["rows"][0]["display"] == HOSTILE
    assert "textContent" in html


def test_html_renders_both_targets_and_matches_report_data(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _corpus(tmp_path, {"math-01": "short snippet"})
    _run(tmp_path, "run-a", [_engine("alpha", "Alpha", 80, 4.0)])
    _run(tmp_path, "run-b", [_engine("alpha", "Alpha", 70, 2.0)])
    assert ocr_bench.main(["evals", "add", "--run", "results/run-a", "--target", "rtx-5090-32gb", "--label", "RTX 5090 32 GB"]) == 0
    assert ocr_bench.main(["evals", "add", "--run", "results/run-b", "--target", "apple-m4-24gb", "--label", "Apple M4 24 GB"]) == 0
    html_path = tmp_path / "report.html"
    json_path = tmp_path / "report-data.json"
    assert ocr_bench.main(["report", "--html", "--out", str(html_path), "--json-out", str(json_path)]) == 0
    html = html_path.read_text(encoding="utf-8")
    assert "RTX 5090 32 GB" in html
    assert "Apple M4 24 GB" in html
    assert not re.search(r"https?://", html)
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert json.loads(_payload(html)) == data
    assert {t["hardware_target"] for t in data["targets"]} == {"rtx-5090-32gb", "apple-m4-24gb"}
    assert "hardware winners" in html.lower()
    assert "Monthly local vs cloud cost" in html
    assert data["hardware_winners"]
    assert data["cost_assumptions"]["pages_per_month"] == 10000
    comp = data["comparisons"][0]
    assert comp["engine_id"] == "alpha"
    assert comp["speed_ratio"] == 0.5
    assert comp["speed_ratio_of"] == "apple-m4-24gb/rtx-5090-32gb"
    again = html_path.read_bytes()
    assert ocr_bench.main(["report", "--html", "--out", str(html_path), "--json-out", str(json_path)]) == 0
    assert html_path.read_bytes() == again
    assert json_path.read_bytes() == json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True).encode("utf-8") + b"\n"


def test_rebuild_rejects_run_dir_that_escapes_the_repo(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    _corpus(tmp_path, {"math-01": "short snippet"})
    _run(tmp_path, "run-a", [_engine("alpha", "Alpha", 80, 4.0)])
    assert ocr_bench.main(["evals", "add", "--run", "results/run-a", "--target", "rtx-5090-32gb", "--label", "RTX 5090 32 GB"]) == 0
    reg_path = tmp_path / "results" / "evals.json"
    reg = json.loads(reg_path.read_text(encoding="utf-8"))
    reg["evals"]["run-a"]["run_dir"] = "../outside"
    reg_path.write_text(json.dumps(reg), encoding="utf-8")

    rc = ocr_bench.main(["evals", "rebuild"])
    err = capsys.readouterr().err
    assert rc == 2
    assert "relative" in err.lower()
    assert not (tmp_path / "results" / "combined" / "leaderboard.json").exists()


def test_rebuild_refuses_when_registry_file_is_missing(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    _corpus(tmp_path, {"math-01": "short snippet"})
    rc = ocr_bench.main(["evals", "rebuild"])
    err = capsys.readouterr().err
    assert rc == 2
    assert "missing" in err.lower()
    assert not (tmp_path / "results" / "combined" / "leaderboard.json").exists()
    assert ocr_bench.main(["evals", "validate"]) == 0


def test_markdown_report_cli_still_reads_one_run(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _run(tmp_path, "run-a", [_engine("alpha", "Alpha", 80, 4.0)])
    out = tmp_path / "one.md"
    assert ocr_bench.main(["report", "--run", "results/run-a", "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "run-a" in text
    assert "Alpha" in text


def test_cost_estimate_math():
    from scoring.cost_calculator import estimate_row_costs

    # 10k pages, 2 s/page => 20_000 s ~ 5.56 h; 250 W => ~1.39 kWh @ $0.15 => ~$0.21 local
    # cloud: 10k/1000 * 1.5 = $15
    row = estimate_row_costs(2.0, 10_000, 1.5, 250.0, 0.15)
    assert row["cloud_usd"] == 15.0
    assert row["processing_hours"] == pytest.approx(20000 / 3600, rel=1e-3)
    assert row["local_electricity_usd"] == pytest.approx(1.3889 * 0.15, rel=1e-2)
    assert row["monthly_savings_usd"] == pytest.approx(15.0 - row["local_electricity_usd"], rel=1e-3)
    assert row["annual_savings_usd"] == pytest.approx(row["monthly_savings_usd"] * 12, rel=1e-3)


def test_hardware_winners_per_target():
    from scoring.cost_calculator import compute_hardware_winners
    from scoring.report import SPECIALTIES

    rows = [
        {
            "hardware_target": "a",
            "label": "A",
            "engine_id": "fast",
            "display": "Fast",
            "overall_score": 70.0,
            "warm_s_per_page": 1.0,
            "peak_vram_delta_mb": 1000,
            "specialty_scores": {"math": 80.0, "finance": 60.0},
            "not_run": False,
            "references_only": False,
        },
        {
            "hardware_target": "a",
            "label": "A",
            "engine_id": "quality",
            "display": "Quality",
            "overall_score": 90.0,
            "warm_s_per_page": 5.0,
            "peak_mem_delta_mb": 8000,
            "mem_kind": "unified-rss",
            "specialty_scores": {"math": 70.0, "finance": 95.0},
            "not_run": False,
            "references_only": False,
        },
    ]
    winners = compute_hardware_winners(rows, list(SPECIALTIES) + ["degraded", "refs"])
    assert len(winners) == 1
    block = winners[0]
    assert block["overall"]["engine_id"] == "quality"
    assert block["overall"]["mem_note"] == "+8000 MB RSS (unified memory)"
    assert block["specialty_winners"]["math"]["engine_id"] == "fast"
    assert block["specialty_winners"]["finance"]["engine_id"] == "quality"
