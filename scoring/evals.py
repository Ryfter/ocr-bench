"""Hardware-target eval registry and the deterministic combined leaderboard.

`results/evals.json` points at run directories. Adding an eval reads `scores.json`
and does not rewrite it. `evals update` replaces only the named engines inside
that one run. `evals rebuild` writes `results/combined/` with no clock time,
so a second run is the same bytes.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from scoring.cost_calculator import DEFAULT_COST_ASSUMPTIONS, compute_hardware_winners
from scoring.html_report import render_interactive_html
from scoring.report import SPECIALTIES, format_total_wall_sec

SCHEMA_VERSION = 1
EVALS_REL = Path("results") / "evals.json"
COMBINED_DIR = Path("results") / "combined"
REPORT_TABS = list(SPECIALTIES) + ["degraded", "refs"]
_VERSION_RE = re.compile(r"-v(\d+(?:\.\d+)*)$")
_SCORE_LISTS = ("synthetic_degradation", "science_references")
_SCORE_OBJECTS = ("specialty_winners", "per_doc_scores")
_DOC_KEYS = (
    "slug",
    "specialty",
    "is_synthetic",
    "synthetic_dpi",
    "skipped",
    "failed_or_empty",
    "text_sim",
    "cer",
    "check_pass_rate",
    "math_score",
    "teds_lite",
    "ref_score",
    "vlm_judge_norm",
)


class EvalError(Exception):
    """A registry or scores problem the CLI should print and reject."""


def atomic_write_text(path: Path, text: str) -> None:
    """Write `text` via a temp file in the same directory, then rename it into place."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix="." + path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def dumps_stable(obj: Any) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def resolve_run(root: Path, run: str) -> Tuple[str, str]:
    """Return `(eval_id, results/<id>)`. Reject absolute paths and anything outside results/."""
    raw = Path(run)
    if raw.is_absolute():
        try:
            raw = raw.resolve().relative_to(root.resolve())
        except ValueError as exc:
            raise EvalError("run must be a relative path results/<id> inside the repo") from exc
    if ".." in raw.parts:
        raise EvalError("run path must not contain ..")
    rel = raw.as_posix().strip("/")
    path = Path(rel)
    if path.parent.as_posix() != "results" or not path.name:
        raise EvalError("run must be results/<id>")
    return path.name, rel


def load_registry(root: Path) -> Dict[str, Any]:
    path = root / EVALS_REL
    if not path.is_file():
        return {"schema_version": SCHEMA_VERSION, "evals": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise EvalError(f"results/evals.json: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("evals"), dict):
        raise EvalError("results/evals.json: expected an object with an evals object")
    return data


def save_registry(root: Path, registry: Dict[str, Any]) -> None:
    payload = {
        "schema_version": SCHEMA_VERSION,
        "evals": registry.get("evals") or {},
    }
    atomic_write_text(root / EVALS_REL, dumps_stable(payload))


def corpus_identity(root: Path) -> Dict[str, str]:
    """Name and version from corpus-manifest.json. Version is `corpus_version` or the trailing `-vN`."""
    path = root / "corpus-manifest.json"
    if not path.is_file():
        return {"name": "", "version": ""}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise EvalError(f"corpus-manifest.json: {exc}") from exc
    name = str(data.get("corpus_name") or "")
    version = data.get("corpus_version")
    if version is None or version == "":
        match = _VERSION_RE.search(name)
        version = match.group(1) if match else ""
    else:
        version = str(version)
    return {"name": name, "version": version}


def scores_problems(label: str, scores: Any) -> List[str]:
    if not isinstance(scores, dict):
        return [f"{label}: scores must be a JSON object"]
    problems: List[str] = []
    if scores.get("schema_version") != SCHEMA_VERSION:
        problems.append(f"{label}: schema_version must be 1")
    for key in ("leaderboard",) + _SCORE_LISTS + _SCORE_OBJECTS:
        if key not in scores:
            problems.append(f"{label}: missing {key}")
    board = scores.get("leaderboard")
    if "leaderboard" in scores and not isinstance(board, list):
        problems.append(f"{label}: leaderboard must be a list")
    elif isinstance(board, list):
        for index, row in enumerate(board):
            if not isinstance(row, dict) or not row.get("engine_id"):
                problems.append(f"{label}: leaderboard[{index}] missing engine_id")
    for key in _SCORE_LISTS:
        if key in scores and not isinstance(scores[key], list):
            problems.append(f"{label}: {key} must be a list")
    for key in _SCORE_OBJECTS:
        if key in scores and not isinstance(scores[key], dict):
            problems.append(f"{label}: {key} must be an object")
    return problems


def _engine_ids(scores: Dict[str, Any]) -> List[str]:
    return [
        row["engine_id"]
        for row in scores.get("leaderboard") or []
        if isinstance(row, dict) and row.get("engine_id")
    ]


def add_eval(root: Path, run: str, target: str, label: str, notes: str = "") -> str:
    """Register a run. Reads its scores and the manifest. Does not write inside the run directory."""
    eval_id, rel = resolve_run(root, run)
    registry = load_registry(root)
    evals = registry["evals"]
    if eval_id in evals:
        raise EvalError(f"eval {eval_id!r} is already registered")
    for other_id, other in evals.items():
        if isinstance(other, dict) and other.get("hardware_target") == target:
            raise EvalError(f"hardware target {target!r} is already registered as {other_id!r}")
    run_dir = root / rel
    scores_path = run_dir / "scores.json"
    if not run_dir.is_dir():
        raise EvalError(f"{rel}: run directory does not exist")
    if not scores_path.is_file():
        raise EvalError(f"{rel}/scores.json is missing")
    try:
        scores = json.loads(scores_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise EvalError(f"{rel}/scores.json: {exc}") from exc
    problems = scores_problems(f"{rel}/scores.json", scores)
    if problems:
        raise EvalError(problems[0])
    evals[eval_id] = {
        "hardware_target": target,
        "label": label,
        "run_dir": rel,
        "engines": _engine_ids(scores),
        "corpus": corpus_identity(root),
        "notes": notes or "",
    }
    save_registry(root, registry)
    return eval_id


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _board_sort_key(row: Dict[str, Any]) -> Tuple[Any, ...]:
    score = row.get("overall_score")
    if not _is_number(score):
        score = -1.0
    group = 2 if row.get("not_run") else (1 if row.get("references_only") else 0)
    return (group, -float(score))


def _pick_winner(scores_map: Dict[str, Any]) -> Tuple[Optional[str], Any]:
    """Same tie rule as aggregate_scores: the earliest engine in the map wins a tie."""
    scored = {key: value for key, value in scores_map.items() if _is_number(value)}
    if not scored:
        return None, None
    best_id = max(scored, key=lambda key: scored[key])
    return best_id, scores_map[best_id]


def _replace_named_rows(dest: Dict[str, Any], key: str, src: Dict[str, Any], engine_ids: Sequence[str]) -> None:
    wanted = set(engine_ids)
    src_rows = {
        row["engine_id"]: row
        for row in (src.get(key) or [])
        if isinstance(row, dict) and row.get("engine_id")
    }
    out: List[Dict[str, Any]] = []
    seen = set()
    for row in dest.get(key) or []:
        if not isinstance(row, dict):
            continue
        eid = row.get("engine_id")
        if eid in wanted:
            if eid in src_rows and eid not in seen:
                out.append(src_rows[eid])
                seen.add(eid)
        else:
            out.append(row)
    for eid in engine_ids:
        if eid not in seen and eid in src_rows:
            out.append(src_rows[eid])
    dest[key] = out


def _splice_scores(dest: Dict[str, Any], src: Dict[str, Any], engine_ids: Sequence[str]) -> List[str]:
    problems = scores_problems("new scores", src)
    if problems:
        raise EvalError(problems[0])
    src_rows = {
        row["engine_id"]: row
        for row in src.get("leaderboard") or []
        if isinstance(row, dict) and row.get("engine_id")
    }
    missing = [eid for eid in engine_ids if eid not in src_rows]
    if missing:
        raise EvalError("engines not in --from scores: " + ",".join(missing))
    by_id: Dict[str, Dict[str, Any]] = {}
    order: List[str] = []
    for row in dest.get("leaderboard") or []:
        if isinstance(row, dict) and row.get("engine_id") and row["engine_id"] not in by_id:
            by_id[row["engine_id"]] = row
            order.append(row["engine_id"])
    for eid in engine_ids:
        by_id[eid] = src_rows[eid]
        if eid not in order:
            order.append(eid)
    dest["leaderboard"] = sorted((by_id[eid] for eid in order), key=_board_sort_key)
    per = dest.setdefault("per_doc_scores", {})
    src_per = src.get("per_doc_scores") or {}
    for eid in engine_ids:
        per[eid] = src_per.get(eid, [])
    for key in _SCORE_LISTS:
        _replace_named_rows(dest, key, src, engine_ids)
    dest_w = dest.setdefault("specialty_winners", {})
    src_w = src.get("specialty_winners") or {}
    specs = list(SPECIALTIES)
    for key in list(dest_w):
        if key not in specs:
            specs.append(key)
    for spec in specs:
        block = dest_w.get(spec)
        if not isinstance(block, dict):
            block = {"winner": None, "winner_score": None, "scores": {}}
            dest_w[spec] = block
        scores_map = block.get("scores")
        if not isinstance(scores_map, dict):
            scores_map = {}
            block["scores"] = scores_map
        src_block = src_w.get(spec) if isinstance(src_w.get(spec), dict) else {}
        src_map = src_block.get("scores") if isinstance(src_block.get("scores"), dict) else {}
        for eid in engine_ids:
            if eid in src_map:
                scores_map[eid] = src_map[eid]
            else:
                scores_map.pop(eid, None)
        winner, winner_score = _pick_winner(scores_map)
        block["winner"] = winner
        block["winner_score"] = winner_score
    return _engine_ids(dest)


def update_eval(root: Path, run: str, engines: Sequence[str], from_scores: Path) -> str:
    """Replace `engines` inside one registered run's scores.json. Other engines and evals stay."""
    engine_ids = [eid.strip() for eid in engines if eid.strip()]
    if not engine_ids:
        raise EvalError("pass at least one engine to --engines")
    eval_id, rel = resolve_run(root, run)
    registry = load_registry(root)
    entry = registry["evals"].get(eval_id)
    if not isinstance(entry, dict):
        raise EvalError(f"eval {eval_id!r} is not registered")
    if entry.get("run_dir") != rel:
        raise EvalError(f"eval {eval_id!r} is registered at {entry.get('run_dir')}, not {rel}")
    scores_path = root / rel / "scores.json"
    if not scores_path.is_file():
        raise EvalError(f"{rel}/scores.json is missing")
    try:
        dest = json.loads(scores_path.read_text(encoding="utf-8"))
        src = json.loads(Path(from_scores).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise EvalError(f"scores.json: {exc}") from exc
    except OSError as exc:
        raise EvalError(f"could not read scores: {exc}") from exc
    new_ids = _splice_scores(dest, src, engine_ids)
    text = json.dumps(dest, indent=2, ensure_ascii=False) + "\n"
    atomic_write_text(scores_path, text)
    entry["engines"] = new_ids
    save_registry(root, registry)
    return eval_id


def list_lines(root: Path, registry: Dict[str, Any]) -> List[str]:
    evals = registry.get("evals") or {}
    if not evals:
        return ["no evals registered"]
    lines = []
    for eid in sorted(evals):
        entry = evals[eid]
        if not isinstance(entry, dict):
            continue
        engines = list(live_engines(root, entry))
        corpus = entry.get("corpus") or {}
        corpus_cell = f"{corpus.get('name', '')} {corpus.get('version', '')}".strip()
        lines.append("\t".join(_cell(part) for part in (
            eid,
            entry.get("hardware_target") or "",
            entry.get("label") or "",
            entry.get("run_dir") or "",
            corpus_cell,
            ",".join(engines),
        )))
    return lines


def _snippet_problem(rel: str, obj: Any) -> Optional[str]:
    longest = 0

    def walk(value: Any) -> None:
        nonlocal longest
        if isinstance(value, str):
            longest = max(longest, len(value))
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(obj)
    if longest <= 200:
        return None
    ident = obj.get("id") if isinstance(obj, dict) else "?"
    return f"{rel}: {ident} string length {longest} > 200"


def manifest_problems(root: Path) -> List[str]:
    path = root / "corpus-manifest.json"
    if not path.is_file():
        return ["corpus-manifest.json is missing"]
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"corpus-manifest.json: {exc}"]
    if not isinstance(manifest, dict):
        return ["corpus-manifest.json: expected an object"]
    problems: List[str] = []
    docs = manifest.get("docs") if isinstance(manifest.get("docs"), list) else []
    synth = manifest.get("synthetic_docs") if isinstance(manifest.get("synthetic_docs"), list) else []
    slugs = {doc.get("slug") for doc in docs + synth if isinstance(doc, dict) and doc.get("slug")}
    for doc in docs:
        if not isinstance(doc, dict):
            continue
        rel = doc.get("checks_relpath")
        if rel and not (root / str(rel)).is_file():
            problems.append(f"{rel}: checks file is missing")
    checks_dir = root / "checks"
    if checks_dir.is_dir():
        for check_path in sorted(checks_dir.glob("*.jsonl")):
            rel = f"checks/{check_path.name}"
            if check_path.stem not in slugs:
                problems.append(f"{rel}: slug is not in the corpus manifest")
            for line_no, line in enumerate(check_path.read_text(encoding="utf-8").splitlines(), start=1):
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError as exc:
                    problems.append(f"{rel}:{line_no}: {exc}")
                    continue
                problem = _snippet_problem(rel, obj)
                if problem:
                    problems.append(problem)
    return problems


def _bad_run_dir(rel: Any) -> Optional[str]:
    """Reject absolute paths and `..` so a registry entry cannot point outside the repo."""
    rel_path = Path(rel) if isinstance(rel, str) else None
    if (
        not isinstance(rel, str)
        or not rel
        or rel.startswith("/")
        or (rel_path is not None and ".." in rel_path.parts)
    ):
        return "run_dir must be a relative path"
    return None


def registry_problems(root: Path, registry: Dict[str, Any]) -> List[str]:
    problems: List[str] = []
    if registry.get("schema_version") != SCHEMA_VERSION:
        problems.append("results/evals.json: schema_version must be 1")
    evals = registry.get("evals")
    if not isinstance(evals, dict):
        return problems + ["results/evals.json: evals must be an object"]
    for eid in sorted(evals):
        entry = evals[eid]
        if not isinstance(entry, dict):
            problems.append(f"{eid}: eval entry must be an object")
            continue
        rel = entry.get("run_dir")
        if _bad_run_dir(rel):
            problems.append(f"{eid}: run_dir must be a relative path")
            continue
        run_dir = root / rel
        if not run_dir.is_dir():
            problems.append(f"{rel}: run directory does not exist")
            continue
        scores_path = run_dir / "scores.json"
        if not scores_path.is_file():
            problems.append(f"{rel}/scores.json is missing")
            continue
        try:
            scores = json.loads(scores_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            problems.append(f"{rel}/scores.json: {exc}")
            continue
        problems.extend(scores_problems(f"{rel}/scores.json", scores))
    return problems


def collect_problems(root: Path) -> List[str]:
    try:
        registry = load_registry(root)
    except EvalError as exc:
        return [str(exc)]
    return registry_problems(root, registry) + manifest_problems(root)


def _optional_number(value: Any) -> Any:
    return value if _is_number(value) else None


def _doc_row(doc: Dict[str, Any]) -> Dict[str, Any]:
    return {key: doc.get(key) for key in _DOC_KEYS}


def _rows_for_eval(eval_id: str, entry: Dict[str, Any], scores: Dict[str, Any]) -> List[Dict[str, Any]]:
    winners = scores.get("specialty_winners") or {}
    synth = {
        row.get("engine_id"): row
        for row in scores.get("synthetic_degradation") or []
        if isinstance(row, dict)
    }
    refs = {
        row.get("engine_id"): row
        for row in scores.get("science_references") or []
        if isinstance(row, dict)
    }
    per_doc = scores.get("per_doc_scores") or {}
    rows = []
    for raw in scores.get("leaderboard") or []:
        if not isinstance(raw, dict) or not raw.get("engine_id"):
            continue
        engine_id = raw["engine_id"]
        speed = raw.get("speed_vram") if isinstance(raw.get("speed_vram"), dict) else {}
        specialty_scores = {}
        for spec in SPECIALTIES:
            block = winners.get(spec) if isinstance(winners.get(spec), dict) else {}
            smap = block.get("scores") if isinstance(block.get("scores"), dict) else {}
            specialty_scores[spec] = smap.get(engine_id)
        synth_row = synth.get(engine_id)
        degraded = None
        if isinstance(synth_row, dict):
            degraded = {
                "sim_150dpi": synth_row.get("sim_150dpi"),
                "sim_96dpi": synth_row.get("sim_96dpi"),
                "degradation_delta": synth_row.get("degradation_delta"),
            }
        ref_row = refs.get(engine_id)
        ref_block = None
        if isinstance(ref_row, dict):
            ref_block = {
                "ref_score": ref_row.get("ref_score"),
                "count_recall": ref_row.get("count_recall"),
                "anchor_fidelity": ref_row.get("anchor_fidelity"),
                "docs_scored": ref_row.get("docs_scored"),
                "references_only": bool(ref_row.get("references_only")),
            }
        docs = [_doc_row(doc) for doc in (per_doc.get(engine_id) or []) if isinstance(doc, dict)]
        docs.sort(key=lambda doc: (str(doc.get("slug") or ""), str(doc.get("specialty") or "")))
        rows.append({
            "eval_id": eval_id,
            "hardware_target": entry.get("hardware_target") or "",
            "label": entry.get("label") or "",
            "run_dir": entry.get("run_dir") or "",
            "engine_id": engine_id,
            "display": raw.get("display") or engine_id,
            "backend": raw.get("backend") or "",
            "version": raw.get("version") or "",
            "device": raw.get("device") or "",
            "references_only": bool(raw.get("references_only")),
            "not_run": bool(raw.get("not_run")),
            "overall_score": raw.get("overall_score") if _is_number(raw.get("overall_score")) else None,
            "components": raw.get("components") if isinstance(raw.get("components"), dict) else {},
            "check_scope": raw.get("check_scope"),
            "text_cer": raw.get("text_cer"),
            "teds_lite": raw.get("teds_lite"),
            "math_score": raw.get("math_score"),
            "ref_score": raw.get("ref_score"),
            "warm_s_per_page": _optional_number(speed.get("warm_median_s_per_page")),
            "cold_s_per_page": _optional_number(speed.get("cold_s_per_page")),
            "total_wall_sec": _optional_number(speed.get("total_wall_sec")),
            "peak_vram_delta_mb": _optional_number(speed.get("peak_vram_delta_mb")),
            "peak_mem_delta_mb": _optional_number(speed.get("peak_mem_delta_mb")),
            "mem_kind": speed.get("mem_kind"),
            "fail_empty_rate": _optional_number(speed.get("fail_empty_rate")),
            "specialty_scores": specialty_scores,
            "degraded": degraded,
            "refs": ref_block,
            "notes": raw.get("notes") or "",
            "docs": docs,
        })
    return rows


def _row_sort_key(row: Dict[str, Any]) -> Tuple[Any, ...]:
    score = row.get("overall_score")
    if not _is_number(score):
        score = -1e18
    return (
        str(row.get("hardware_target") or ""),
        1 if row.get("not_run") else 0,
        1 if row.get("references_only") else 0,
        -float(score),
        str(row.get("engine_id") or ""),
        str(row.get("eval_id") or ""),
    )


def _load_pairs(root: Path, registry: Dict[str, Any]) -> List[Tuple[str, Dict[str, Any], Dict[str, Any]]]:
    pairs = []
    for eval_id in sorted(registry.get("evals") or {}):
        entry = registry["evals"][eval_id]
        if not isinstance(entry, dict):
            raise EvalError(f"{eval_id}: eval entry must be an object")
        rel = entry.get("run_dir")
        if _bad_run_dir(rel):
            raise EvalError(f"{eval_id}: run_dir must be a relative path")
        scores_path = root / rel / "scores.json"
        if not scores_path.is_file():
            raise EvalError(f"{rel}/scores.json is missing")
        scores = json.loads(scores_path.read_text(encoding="utf-8"))
        problems = scores_problems(f"{rel}/scores.json", scores)
        if problems:
            raise EvalError(problems[0])
        pairs.append((eval_id, entry, scores))
    return pairs


def build_report_data(root: Path) -> Dict[str, Any]:
    if not (root / EVALS_REL).is_file():
        raise EvalError("results/evals.json is missing")
    registry = load_registry(root)
    pairs = _load_pairs(root, registry)
    targets = []
    rows: List[Dict[str, Any]] = []
    for eval_id, entry, scores in pairs:
        targets.append({
            "eval_id": eval_id,
            "hardware_target": entry.get("hardware_target") or "",
            "label": entry.get("label") or "",
            "run_dir": entry.get("run_dir") or "",
            "corpus": entry.get("corpus") if isinstance(entry.get("corpus"), dict) else {"name": "", "version": ""},
            "notes": entry.get("notes") or "",
        })
        rows.extend(_rows_for_eval(eval_id, entry, scores))
    targets.sort(key=lambda item: (item["hardware_target"], item["eval_id"]))
    rows.sort(key=_row_sort_key)
    ordered = [item["hardware_target"] for item in targets]
    by_engine: Dict[str, List[Dict[str, Any]]] = {}
    for row in rows:
        by_engine.setdefault(row["engine_id"], []).append(row)
    comparisons = []
    for engine_id in sorted(by_engine):
        group = by_engine[engine_id]
        warm = {row["hardware_target"]: row.get("warm_s_per_page") for row in group}
        score = {row["hardware_target"]: row.get("overall_score") for row in group}
        target_rows = []
        for target in targets:
            tid = target["hardware_target"]
            target_rows.append({
                "hardware_target": tid,
                "label": target["label"],
                "overall_score": score.get(tid),
                "warm_s_per_page": warm.get(tid),
                "total_wall_sec": next(
                    (r.get("total_wall_sec") for r in group if r.get("hardware_target") == tid),
                    None,
                ),
            })
        ratio = None
        ratio_of = None
        if len(ordered) >= 2:
            first, second = ordered[0], ordered[1]
            ratio_of = f"{first}/{second}"
            left, right = warm.get(first), warm.get(second)
            if _is_number(left) and _is_number(right) and float(right) != 0.0:
                ratio = round(float(left) / float(right), 4)
        comparisons.append({
            "engine_id": engine_id,
            "display": group[0]["display"],
            "targets": target_rows,
            "speed_ratio": ratio,
            "speed_ratio_of": ratio_of,
        })
    specialty_tabs = list(REPORT_TABS)
    return {
        "schema_version": SCHEMA_VERSION,
        "targets": targets,
        "specialties": specialty_tabs,
        "rows": rows,
        "comparisons": comparisons,
        "hardware_winners": compute_hardware_winners(rows, specialty_tabs),
        "cost_assumptions": dict(DEFAULT_COST_ASSUMPTIONS),
    }


def _summary_row(row: Dict[str, Any]) -> Dict[str, Any]:
    return {key: value for key, value in row.items() if key not in ("docs", "notes")}


def _cell(value: Any) -> str:
    return str(value).replace("\t", " ").replace("\r", " ").replace("\n", " ")


def _md(text: Any) -> str:
    return str("" if text is None else text).replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()


def _fmt_num(value: Any, digits: int = 1) -> str:
    if not _is_number(value):
        return "—"
    return f"{float(value):.{digits}f}"


def _fmt_pct(value: Any) -> str:
    if not _is_number(value):
        return "—"
    return f"{float(value) * 100:.1f}%"


def _fmt_delta(value: Any) -> str:
    if not _is_number(value):
        return "—"
    return f"{float(value) * 100:+.1f} pts"


def _mem_cell(row: Dict[str, Any]) -> str:
    if _is_number(row.get("peak_vram_delta_mb")):
        return f"+{float(row['peak_vram_delta_mb']):.0f} MB"
    if row.get("mem_kind") == "unified-rss" and _is_number(row.get("peak_mem_delta_mb")):
        return f"+{float(row['peak_mem_delta_mb']):.0f} MB (RSS)"
    return "—"


def render_scoresheet(board: Dict[str, Any]) -> str:
    """Markdown combined sheet. No clock time, so rebuild is byte-identical."""
    lines: List[str] = []
    rows = board.get("rows") or []
    targets = board.get("targets") or []
    lines.append("# ocr-bench combined scoresheet")
    lines.append("")
    lines.append("Built by `ocr-bench evals rebuild` from `results/evals.json`. Running rebuild again writes the same bytes.")
    lines.append("")
    lines.append("## Targets")
    lines.append("")
    lines.append("| Target | Label | Run | Corpus |")
    lines.append("|---|---|---|---|")
    for target in targets:
        corpus = target.get("corpus") or {}
        version = corpus.get("version") or ""
        name = corpus.get("name") or ""
        corpus_cell = f"{name} v{version}".strip() if version else name
        lines.append(
            f"| `{_md(target.get('hardware_target'))}` | {_md(target.get('label'))} "
            f"| `{_md(target.get('run_dir'))}` | {_md(corpus_cell)} |"
        )
    lines.append("")
    lines.append("## Leaderboard")
    lines.append("")
    lines.append("| Target | Rank | Engine | Overall | Warm s/p | Total Wall | Fail/Empty | Mem |")
    lines.append("|---|---:|---|---:|---:|---:|---:|---:|")
    ranks: Dict[str, int] = {}
    for row in rows:
        target = str(row.get("hardware_target") or "")
        if row.get("not_run"):
            rank = "—"
        elif row.get("references_only"):
            rank = "ref-only"
        else:
            ranks[target] = ranks.get(target, 0) + 1
            rank = str(ranks[target])
        lines.append(
            f"| `{_md(target)}` | {rank} | **{_md(row.get('display'))}** (`{_md(row.get('engine_id'))}`) "
            f"| {_fmt_num(row.get('overall_score'), 1)} | {_fmt_num(row.get('warm_s_per_page'), 2)} "
            f"| {format_total_wall_sec(row.get('total_wall_sec'))} "
            f"| {_fmt_pct(row.get('fail_empty_rate'))} | {_mem_cell(row)} |"
        )
    lines.append("")
    if any(row.get("mem_kind") == "unified-rss" for row in rows):
        lines.append(
            "Memory marked `(RSS)` is the runner process tree's peak resident memory on unified memory. "
            "It is not comparable 1:1 with a CUDA VRAM delta. See `docs/METHODOLOGY.md`."
        )
        lines.append("")
    lines.append("## Specialty scores")
    lines.append("")
    for spec in SPECIALTIES:
        lines.append(f"### {spec}")
        lines.append("")
        lines.append("| Target | Engine | Score |")
        lines.append("|---|---|---:|")
        ranked = sorted(
            (row for row in rows if not row.get("references_only") and not row.get("not_run")),
            key=lambda row: (
                str(row.get("hardware_target") or ""),
                -float(row["specialty_scores"].get(spec))
                if _is_number((row.get("specialty_scores") or {}).get(spec))
                else 1e18,
                str(row.get("engine_id") or ""),
            ),
        )
        for row in ranked:
            lines.append(
                f"| `{_md(row.get('hardware_target'))}` | `{_md(row.get('engine_id'))}` "
                f"| {_fmt_num((row.get('specialty_scores') or {}).get(spec), 1)} |"
            )
        lines.append("")
    lines.append("## Degradation")
    lines.append("")
    lines.append("| Target | Engine | 150 DPI sim | 96 DPI sim | Delta (96−150) |")
    lines.append("|---|---|---:|---:|---:|")
    for row in rows:
        degraded = row.get("degraded") or {}
        lines.append(
            f"| `{_md(row.get('hardware_target'))}` | `{_md(row.get('engine_id'))}` "
            f"| {_fmt_pct(degraded.get('sim_150dpi'))} | {_fmt_pct(degraded.get('sim_96dpi'))} "
            f"| {_fmt_delta(degraded.get('degradation_delta'))} |"
        )
    lines.append("")
    lines.append("## References")
    lines.append("")
    lines.append("| Target | Engine | Ref score | Docs |")
    lines.append("|---|---|---:|---:|")
    for row in rows:
        ref = row.get("refs") or {}
        lines.append(
            f"| `{_md(row.get('hardware_target'))}` | `{_md(row.get('engine_id'))}` "
            f"| {_fmt_pct(ref.get('ref_score'))} | {ref.get('docs_scored') if ref.get('docs_scored') is not None else '—'} |"
        )
    lines.append("")
    return "\n".join(lines)


def rebuild(root: Path) -> None:
    data = build_report_data(root)
    board = {
        "schema_version": SCHEMA_VERSION,
        "targets": data["targets"],
        "rows": [_summary_row(row) for row in data["rows"]],
    }
    out_dir = root / COMBINED_DIR
    atomic_write_text(out_dir / "leaderboard.json", dumps_stable(board))
    atomic_write_text(out_dir / "SCORESHEET.md", render_scoresheet(board))


def write_interactive_report(root: Path, html_out: Path, json_out: Path) -> Dict[str, Any]:
    data = build_report_data(root)
    atomic_write_text(json_out, dumps_stable(data))
    atomic_write_text(html_out, render_interactive_html(data))
    return data


def live_engines(root: Path, entry: Dict[str, Any]) -> Iterable[str]:
    """Prefer the engines currently in scores.json. Fall back to the registry list."""
    stored = list(entry.get("engines") or [])
    rel = entry.get("run_dir")
    if not isinstance(rel, str):
        return stored
    path = root / rel / "scores.json"
    if not path.is_file():
        return stored
    try:
        live = _engine_ids(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError):
        return stored
    return live or stored
