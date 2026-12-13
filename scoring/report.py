"""Score aggregation (`scores.json`) and Markdown scoresheet renderer (`report.md`).

Implements exact weights and tables specified in docs/METHODOLOGY.md:
- Overall weighted leaderboard (with automatic active-weight renormalization)
- Per-specialty winner matrix (math, finance, science, business, diagrams, pictures)
- Speed & VRAM table (cold vs warm s/page, peak VRAM delta above pre-run idle baseline)
- Synthetic-degradation table (150 DPI vs 96 DPI, delta)
- Scholarly references table (science docs + GROBID)
- Unit-test check breakdown by type (pooled passed/total)
- Per-document diagnostic breakdown appendix
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple


BASE_WEIGHTS: Dict[str, float] = {
    "check_pass_rate": 0.35,
    "synth_sim": 0.20,
    "text_sim": 0.15,
    "struct_math": 0.15,
    "vlm_judge_norm": 0.10,
    "reliability": 0.05,
}

SPECIALTIES = ("math", "finance", "science", "business", "diagrams", "pictures")


def _md_escape(text: Any) -> str:
    s = str(text if text is not None else "")
    return s.replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()


def _mean_opt(vals: List[Optional[float]]) -> Optional[float]:
    clean = [v for v in vals if v is not None]
    return round(sum(clean) / len(clean), 4) if clean else None


def _pooled_check_rate(docs: List[Dict[str, Any]]) -> Optional[float]:
    """Pooled sum(passed) / sum(total) across docs (matching METHODOLOGY.md)."""
    total = sum(int(d.get("check_total") or 0) for d in docs)
    if total > 0:
        passed = sum(int(d.get("check_passed") or 0) for d in docs)
        return round(passed / total, 4)
    # Backward-compatible fallback for synthetic test fixtures providing only check_pass_rate
    return _mean_opt([d.get("check_pass_rate") for d in docs])


def _pooled_by_type_rates(docs: List[Dict[str, Any]]) -> Dict[str, Optional[float]]:
    out: Dict[str, Optional[float]] = {}
    for ctype in ("present", "absent", "order", "table_cell", "math"):
        tot = 0
        pas = 0
        has_counts = False
        for d in docs:
            bt = d.get("check_by_type") or {}
            if ctype in bt and isinstance(bt[ctype], dict):
                has_counts = True
                tot += int(bt[ctype].get("total") or 0)
                pas += int(bt[ctype].get("passed") or 0)
        if has_counts and tot > 0:
            out[ctype] = round(pas / tot, 4)
        else:
            vals = [
                (d.get("check_by_type_rates") or {}).get(ctype)
                for d in docs
                if (d.get("check_by_type_rates") or {}).get(ctype) is not None
            ]
            out[ctype] = _mean_opt(vals)
    return out


def _check_scope(docs: List[Dict[str, Any]]) -> Optional[str]:
    """`page`, `document`, or `mixed` across successful docs (failed docs have no page split)."""
    scopes = {d.get("check_scope") for d in docs if not d.get("failed_or_empty") and d.get("check_scope")}
    if len(scopes) > 1:
        return "mixed"
    return scopes.pop() if scopes else None


def _fmt_pct(val: Optional[float], decimals: int = 1) -> str:
    if val is None:
        return "—"
    return f"{val * 100:.{decimals}f}%"


def _fmt_num(val: Optional[float], decimals: int = 2, suffix: str = "") -> str:
    if val is None:
        return "—"
    return f"{val:.{decimals}f}{suffix}"


def format_total_wall_sec(sec: Optional[float]) -> str:
    """Human-readable end-to-end wall time for a full engine run (failures included)."""
    if sec is None or not isinstance(sec, (int, float)):
        return "—"
    if not math.isfinite(sec) or sec < 0:
        return "—"
    total = int(round(float(sec)))
    if total >= 3600:
        hours = total // 3600
        minutes = (total % 3600) // 60
        return f"{hours}h {minutes}m" if minutes else f"{hours}h"
    if total >= 60:
        minutes = total // 60
        seconds = total % 60
        return f"{minutes}m {seconds}s"
    return f"{total}s"


def compute_weighted_score(
    components: Dict[str, Optional[float]],
    weights: Dict[str, float] = BASE_WEIGHTS,
) -> Tuple[Optional[float], Dict[str, float]]:
    """Compute 0..100 weighted score over available components, renormalizing weights."""
    active = {k: w for k, w in weights.items() if components.get(k) is not None}
    total_w = sum(active.values())
    if total_w <= 0:
        return (None, {})
    norm_w = {k: round(w / total_w, 4) for k, w in active.items()}
    score = sum(components[k] * (w / total_w) for k, w in active.items()) * 100.0
    return (round(score, 2), norm_w)


def _specialty_weights(specialty: str) -> Dict[str, float]:
    """Per-specialty weights with split `teds_lite` and `math_score` plus `ref_score` on science."""
    w: Dict[str, float] = {
        "check_pass_rate": 0.35,
        "synth_sim": 0.20,
        "text_sim": 0.15,
        "teds_lite": 0.075,
        "math_score": 0.075,
        "vlm_judge_norm": 0.10,
        "reliability": 0.05,
    }
    if specialty == "math":
        w["math_score"] = 0.30   # 2x the 0.15 struct/math bucket
    elif specialty == "finance":
        w["teds_lite"] = 0.30    # 2x the 0.15 struct/math bucket
    elif specialty == "science":
        w["ref_score"] = 0.20    # explicit scholarly bibliography fidelity weight
    elif specialty in ("diagrams", "pictures"):
        w["vlm_judge_norm"] = 0.25
        w["check_pass_rate"] = 0.45
    return w


def _extract_run_offline_env(run_results: Dict[str, Any]) -> Dict[str, str]:
    top = run_results.get("offline_env")
    if isinstance(top, dict) and top:
        return {str(k): str(v) for k, v in top.items()}
    for eng in run_results.get("engines", []):
        oe = eng.get("offline_env")
        if isinstance(oe, dict) and oe:
            return {str(k): str(v) for k, v in oe.items()}
    return {}


def aggregate_scores(
    run_results: Dict[str, Any],
    doc_scores_by_engine: Dict[str, List[Dict[str, Any]]],
) -> Dict[str, Any]:
    """Assemble `scores.json` (schema_version=1) from per-engine per-doc scores."""
    leaderboard: List[Dict[str, Any]] = []
    specialty_scores: Dict[str, Dict[str, Optional[float]]] = {s: {} for s in SPECIALTIES}
    synth_rows: List[Dict[str, Any]] = []
    science_ref_rows: List[Dict[str, Any]] = []

    for eng in run_results.get("engines", []):
        eid = eng["engine_id"]
        summary = eng.get("summary", {})
        ref_only = bool(eng.get("references_only", False))
        dscores = doc_scores_by_engine.get(eid, [])

        real_scores = [d for d in dscores if not d.get("is_synthetic") and not d.get("skipped")]
        synth_scores = [d for d in dscores if d.get("is_synthetic") and not d.get("skipped")]

        attempted_docs = int(summary.get("attempted_docs", 0))
        not_run = (attempted_docs == 0)

        if not_run:
            check_pass = text_sim = text_cer = synth_sim = teds = math_s = struct_math = None
            vlm_norm = ref_score = reliability = None
            overall, active_weights = None, {}
            by_type_agg = {t: None for t in ("present", "absent", "order", "table_cell", "math")}
            fail_empty_rate = None
        else:
            check_pass = _pooled_check_rate(real_scores)
            text_sim = _mean_opt([d.get("text_sim") for d in real_scores])
            text_cer = _mean_opt([d.get("cer") for d in real_scores])
            synth_sim = _mean_opt([d.get("text_sim") for d in synth_scores])
            teds = _mean_opt([d.get("teds_lite") for d in real_scores])
            math_s = _mean_opt([d.get("math_score") for d in real_scores])
            struct_math = _mean_opt([teds, math_s])
            vlm_norm = _mean_opt([d.get("vlm_judge_norm") for d in real_scores])
            ref_score = _mean_opt([d.get("ref_score") for d in real_scores if d.get("specialty") == "science"])
            raw_fer = summary.get("fail_empty_rate")
            fail_empty_rate = float(raw_fer) if raw_fer is not None else None
            reliability = round(1.0 - fail_empty_rate, 4) if fail_empty_rate is not None else None

            components_tmp = {
                "check_pass_rate": check_pass,
                "synth_sim": synth_sim,
                "text_sim": text_sim,
                "struct_math": struct_math,
                "vlm_judge_norm": vlm_norm,
                "reliability": reliability,
            }
            overall, active_weights = (None, {}) if ref_only else compute_weighted_score(components_tmp)
            by_type_agg = _pooled_by_type_rates(real_scores)

        components = {
            "check_pass_rate": check_pass,
            "synth_sim": synth_sim,
            "text_sim": text_sim,
            "struct_math": struct_math,
            "vlm_judge_norm": vlm_norm,
            "reliability": reliability,
        }

        leaderboard.append({
            "engine_id": eid,
            "display": eng.get("display", eid),
            "backend": eng.get("backend", ""),
            "version": eng.get("version", ""),
            "device": eng.get("device", ""),
            "references_only": ref_only,
            "not_run": not_run,
            "overall_score": overall,
            "active_weights": active_weights,
            "components": components,
            "check_by_type": by_type_agg,
            "check_scope": _check_scope(real_scores),
            "text_cer": text_cer,
            "teds_lite": teds,
            "math_score": math_s,
            "ref_score": ref_score,
            "speed_vram": {
                "attempted_docs": attempted_docs,
                "total_pages": summary.get("total_pages", 0),
                "total_wall_sec": summary.get("total_wall_sec"),
                "cold_sec": summary.get("cold_sec"),
                "cold_s_per_page": summary.get("cold_s_per_page"),
                "warm_median_s_per_page": summary.get("warm_median_s_per_page"),
                "warm_mean_s_per_page": summary.get("warm_mean_s_per_page"),
                "peak_vram_delta_mb": summary.get("peak_vram_delta_mb"),
                "peak_vram_raw_mb": summary.get("peak_vram_raw_mb"),
                "peak_mem_delta_mb": summary.get("peak_mem_delta_mb"),
                "mem_kind": summary.get("mem_kind"),
                "fail_empty_rate": fail_empty_rate,
            },
            "notes": eng.get("notes", ""),
        })

        # Per-specialty scores (excluding references-only and not-run engines)
        if not ref_only and not not_run:
            for spec in SPECIALTIES:
                sdocs = [d for d in dscores if d.get("specialty") == spec and not d.get("skipped")]
                if not sdocs:
                    specialty_scores[spec][eid] = None
                    continue
                s_real = [d for d in sdocs if not d.get("is_synthetic")]
                s_synth = [d for d in sdocs if d.get("is_synthetic")]
                s_comps: Dict[str, Optional[float]] = {
                    "check_pass_rate": _pooled_check_rate(s_real),
                    "synth_sim": _mean_opt([d.get("text_sim") for d in s_synth]),
                    "text_sim": _mean_opt([d.get("text_sim") for d in s_real]),
                    "teds_lite": _mean_opt([d.get("teds_lite") for d in s_real]),
                    "math_score": _mean_opt([d.get("math_score") for d in s_real]),
                    "vlm_judge_norm": _mean_opt([d.get("vlm_judge_norm") for d in s_real]),
                    "reliability": _mean_opt([0.0 if d.get("failed_or_empty") else 1.0 for d in sdocs]),
                }
                if spec == "science":
                    s_comps["ref_score"] = _mean_opt([d.get("ref_score") for d in s_real])
                s_val, _ = compute_weighted_score(s_comps, weights=_specialty_weights(spec))
                specialty_scores[spec][eid] = s_val

        # Synthetic 150 vs 96 DPI degradation
        s150 = _mean_opt([d.get("text_sim") for d in synth_scores if d.get("synthetic_dpi") == 150])
        s96 = _mean_opt([d.get("text_sim") for d in synth_scores if d.get("synthetic_dpi") == 96])
        cer150 = _mean_opt([d.get("cer") for d in synth_scores if d.get("synthetic_dpi") == 150])
        cer96 = _mean_opt([d.get("cer") for d in synth_scores if d.get("synthetic_dpi") == 96])
        delta = round(s96 - s150, 4) if (s150 is not None and s96 is not None) else None
        if synth_scores:
            synth_rows.append({
                "engine_id": eid,
                "display": eng.get("display", eid),
                "sim_150dpi": s150,
                "cer_150dpi": cer150,
                "sim_96dpi": s96,
                "cer_96dpi": cer96,
                "degradation_delta": delta,
            })

        # Scholarly references table
        sci_refs = [d for d in real_scores if d.get("specialty") == "science" and d.get("ref_score") is not None]
        if sci_refs:
            science_ref_rows.append({
                "engine_id": eid,
                "display": eng.get("display", eid),
                "references_only": ref_only,
                "docs_scored": len(sci_refs),
                "ref_score": _mean_opt([d.get("ref_score") for d in sci_refs]),
                "count_recall": _mean_opt([d.get("ref_count_recall") for d in sci_refs]),
                "anchor_fidelity": _mean_opt([d.get("ref_anchor_fidelity") for d in sci_refs]),
            })

    # Sort leaderboard descending by overall_score (ranked first, then ref-only, then not_run)
    leaderboard.sort(
        key=lambda r: (
            2 if r.get("not_run") else (1 if r["references_only"] else 0),
            -(r["overall_score"] if r["overall_score"] is not None else -1.0),
        )
    )
    science_ref_rows.sort(key=lambda r: -(r["ref_score"] if r["ref_score"] is not None else -1.0))

    # Determine per-specialty winners
    specialty_winners: Dict[str, Dict[str, Any]] = {}
    for spec in SPECIALTIES:
        scored = {k: v for k, v in specialty_scores[spec].items() if v is not None}
        winner = max(scored, key=lambda k: scored[k]) if scored else None
        specialty_winners[spec] = {
            "winner": winner,
            "winner_score": scored[winner] if winner else None,
            "scores": specialty_scores[spec],
        }

    return {
        "schema_version": 1,
        "run_id": run_results.get("run_id", ""),
        "timestamp_utc": run_results.get("timestamp_utc", ""),
        "hardware": run_results.get("hardware", {}),
        "offline_mode": run_results.get("offline_mode", True),
        "offline_env": _extract_run_offline_env(run_results),
        "base_weights": BASE_WEIGHTS,
        "leaderboard": leaderboard,
        "specialty_winners": specialty_winners,
        "synthetic_degradation": synth_rows,
        "science_references": science_ref_rows,
        "per_doc_scores": doc_scores_by_engine,
    }


def _mem_delta_cell(sv: Dict[str, Any]) -> str:
    if sv.get("peak_vram_delta_mb") is not None:
        return f"+{sv['peak_vram_delta_mb']:.0f} MB"
    if sv.get("peak_mem_delta_mb") is not None and sv.get("mem_kind") == "unified-rss":
        return f"+{sv['peak_mem_delta_mb']:.0f} MB (RSS)"
    return "—"


def _hardware_label(hw: Dict[str, Any]) -> str:
    if hw.get("gpu"):
        vram_tot = f" ({hw['vram_total_mb']:.0f} MiB)" if hw.get("vram_total_mb") else ""
        return f"{_md_escape(hw['gpu'])}{vram_tot}"
    if hw.get("chip"):
        mem = f", {hw['total_memory_gb']:.0f} GB unified memory" if hw.get("total_memory_gb") else ""
        os_s = f", {_md_escape(hw['os_version'])}" if hw.get("os_version") else ""
        return f"{_md_escape(hw['chip'])}{mem}{os_s}"
    return "CPU-only"


def render_markdown_report(scores: Dict[str, Any]) -> str:
    """Render the full ocr-bench Markdown scoresheet including per-doc appendix."""
    lines: List[str] = []
    run_id = scores.get("run_id", "unknown")
    hw = scores.get("hardware") or {}
    offline_mode = bool(scores.get("offline_mode", True))
    offline_env = scores.get("offline_env") or {}
    if offline_env:
        flags_str = ", ".join(f"`{k}={v}`" for k, v in sorted(offline_env.items()))
        offline_line = f"`{offline_mode}` ({flags_str})"
    else:
        offline_line = f"`{offline_mode}`"

    lines.append(f"# ocr-bench Report — `{_md_escape(run_id)}`")
    lines.append("")
    lines.append(f"- **Timestamp (UTC):** {scores.get('timestamp_utc', 'n/a')}")
    lines.append(f"- **Hardware:** {_hardware_label(hw)}")
    lines.append(f"- **Offline conversion mode:** {offline_line}")
    lines.append("- **Methodology:** See `docs/METHODOLOGY.md` (weights renormalized automatically over active metrics).")
    lines.append(
        f"- **Regenerate:** `ocr-bench report --run results/{_md_escape(run_id)} "
        f"--out results/{_md_escape(run_id)}/SCORESHEET.md` (reads only `scores.json`)."
    )
    lines.append("")

    all_rows = scores.get("leaderboard", [])
    active_rows = [r for r in all_rows if not r.get("not_run") and (r.get("speed_vram", {}).get("attempted_docs", 0) > 0)]
    skipped_rows = [r for r in all_rows if r not in active_rows]
    unified = any(r.get("speed_vram", {}).get("mem_kind") == "unified-rss" for r in active_rows)
    mem_hdr = "Peak Mem Δ" if unified else "Peak VRAM Δ"

    # 1. Overall Weighted Leaderboard (omits engines with 0 attempted docs)
    lines.append("## 1. Overall Weighted Leaderboard")
    lines.append("")
    lines.append(
        f"| Rank | Engine | Overall (0–100) | Checks% | Synth OCR% | Text Sim% | Struct/Math% "
        f"| VLM Judge% | Fail/Empty% | Warm s/p | Total Wall | {mem_hdr} |"
    )
    lines.append("|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    rank = 0
    for row in active_rows:
        comps = row.get("components", {})
        sv = row.get("speed_vram", {})
        if row.get("references_only"):
            rk_str = "ref-only"
            ov_str = "ref-only"
        else:
            rank += 1
            rk_str = str(rank)
            ov_str = _fmt_num(row.get("overall_score"), 1)
        vram_s = _mem_delta_cell(sv)
        lines.append(
            f"| {rk_str} | **{_md_escape(row['display'])}** (`{_md_escape(row['engine_id'])}`) "
            f"| **{ov_str}** "
            f"| {_fmt_pct(comps.get('check_pass_rate'))} "
            f"| {_fmt_pct(comps.get('synth_sim'))} "
            f"| {_fmt_pct(comps.get('text_sim'))} "
            f"| {_fmt_pct(comps.get('struct_math'))} "
            f"| {_fmt_pct(comps.get('vlm_judge_norm'))} "
            f"| {_fmt_pct(sv.get('fail_empty_rate'))} "
            f"| {_fmt_num(sv.get('warm_median_s_per_page'), 2, 's')} "
            f"| {format_total_wall_sec(sv.get('total_wall_sec'))} "
            f"| {vram_s} |"
        )
    lines.append("")
    if unified:
        lines.append(
            "> **Memory:** `(RSS)` is the runner process tree's peak resident memory on unified memory "
            "(plus the Ollama server's growth for Ollama engines). It is not comparable 1:1 with a CUDA "
            "VRAM delta. See `docs/METHODOLOGY.md`."
        )
        lines.append("")
    doc_scoped = [
        r for r in active_rows
        if not r.get("references_only") and r.get("check_scope") in ("document", "mixed")
    ]
    if doc_scoped:
        names = ", ".join(f"`{_md_escape(r['engine_id'])}`" for r in doc_scoped)
        lines.append(
            f"> **Check scope:** {names} wrote no per-page output, so its unit checks were scored against "
            "the whole document. Every other engine is scored per page. See `docs/METHODOLOGY.md`."
        )
        lines.append("")
    if skipped_rows:
        skipped_desc = ", ".join(
            f"`{_md_escape(r['engine_id'])}` ({_md_escape(r.get('notes') or '0 docs attempted')})"
            for r in skipped_rows
        )
        lines.append(f"> **Omitted from ranked table (0 docs attempted):** {skipped_desc}")
        lines.append("")

    # 2. Per-Specialty Winner Matrix
    lines.append("## 2. Per-Specialty Winner Matrix")
    lines.append("")
    lines.append(
        "`pictures` is the image cheat-sheet set (visual cheat sheets, field cards, and other image-only layouts). "
        "GROBID is omitted here and scored only under scholarly references."
    )
    lines.append("")
    gen_engines = [r["engine_id"] for r in active_rows if not r.get("references_only")]
    header = "| Specialty | Winner | " + " | ".join(f"`{_md_escape(e)}`" for e in gen_engines) + " |"
    sep = "|---|---|" + "|".join("---:" for _ in gen_engines) + "|"
    lines.append(header)
    lines.append(sep)
    spec_winners = scores.get("specialty_winners", {})
    for spec in SPECIALTIES:
        sw = spec_winners.get(spec, {})
        win = sw.get("winner")
        win_label = f"**{_md_escape(win)}** ({sw['winner_score']:.1f})" if win else "—"
        cells = []
        for eid in gen_engines:
            v = (sw.get("scores") or {}).get(eid)
            cells.append(_fmt_num(v, 1))
        lines.append(f"| `{spec}` | {win_label} | " + " | ".join(cells) + " |")
    lines.append("")

    # 3. Speed & VRAM Table
    lines.append("## 3. Speed & Peak Memory" if unified else "## 3. Speed & Peak VRAM")
    lines.append("")
    lines.append(
        "| Engine | Backend | Docs | Pages | Total Wall | Cold Wall | Cold s/p | Warm Med s/p | Warm Mean s/p "
        f"| {mem_hdr} | Peak Raw VRAM |"
    )
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for row in active_rows:
        sv = row.get("speed_vram", {})
        vd = _mem_delta_cell(sv)
        vr = f"{sv['peak_vram_raw_mb']:.0f} MB" if sv.get("peak_vram_raw_mb") is not None else "—"
        lines.append(
            f"| {_md_escape(row['display'])} "
            f"| `{_md_escape(row.get('backend') or row['engine_id'])}` "
            f"| {sv.get('attempted_docs', 0)} "
            f"| {sv.get('total_pages', 0)} "
            f"| {format_total_wall_sec(sv.get('total_wall_sec'))} "
            f"| {_fmt_num(sv.get('cold_sec'), 2, 's')} "
            f"| {_fmt_num(sv.get('cold_s_per_page'), 2, 's')} "
            f"| {_fmt_num(sv.get('warm_median_s_per_page'), 2, 's')} "
            f"| {_fmt_num(sv.get('warm_mean_s_per_page'), 2, 's')} "
            f"| {vd} | {vr} |"
        )
    lines.append("")

    # 4. Synthetic Stress-Set Degradation Table
    synth_rows = scores.get("synthetic_degradation", [])
    if synth_rows:
        lines.append("## 4. Synthetic Stress Set (Image-Only, 1.5° Skew + Noise/JPEG)")
        lines.append("")
        lines.append("| Engine | 150 DPI Sim% | 150 DPI CER% | 96 DPI Sim% | 96 DPI CER% | Degradation Δ (96−150) |")
        lines.append("|---|---:|---:|---:|---:|---:|")
        for r in synth_rows:
            delta_s = f"{r['degradation_delta'] * 100:+.1f} pts" if r.get("degradation_delta") is not None else "—"
            lines.append(
                f"| {_md_escape(r['display'])} "
                f"| {_fmt_pct(r.get('sim_150dpi'))} "
                f"| {_fmt_pct(r.get('cer_150dpi'))} "
                f"| {_fmt_pct(r.get('sim_96dpi'))} "
                f"| {_fmt_pct(r.get('cer_96dpi'))} "
                f"| {delta_s} |"
            )
        lines.append("")

    # 5. Scholarly References Table (Science / GROBID)
    sci_rows = scores.get("science_references", [])
    if sci_rows:
        lines.append("## 5. Scholarly Reference Extraction (`science` docs)")
        lines.append("")
        lines.append("| Engine | Scope | Docs | Ref Score% | Count Recall% | Anchor Fidelity% |")
        lines.append("|---|---|---:|---:|---:|---:|")
        for r in sci_rows:
            scope = "references-only" if r.get("references_only") else "full-doc"
            lines.append(
                f"| {_md_escape(r['display'])} | {scope} | {r['docs_scored']} "
                f"| {_fmt_pct(r.get('ref_score'))} "
                f"| {_fmt_pct(r.get('count_recall'))} "
                f"| {_fmt_pct(r.get('anchor_fidelity'))} |"
            )
        lines.append("")

    # 6. Unit-Test Check Breakdown by Type
    lines.append("## 6. Unit-Test Check Pass Rate by Type (olmOCR-Bench Style)")
    lines.append("")
    lines.append("| Engine | Overall Checks% | Present% | Absent% | Order% | Table Cell% | Math% |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for row in active_rows:
        if row.get("references_only"):
            continue
        bt = row.get("check_by_type", {})
        lines.append(
            f"| {_md_escape(row['display'])} "
            f"| {_fmt_pct(row.get('components', {}).get('check_pass_rate'))} "
            f"| {_fmt_pct(bt.get('present'))} "
            f"| {_fmt_pct(bt.get('absent'))} "
            f"| {_fmt_pct(bt.get('order'))} "
            f"| {_fmt_pct(bt.get('table_cell'))} "
            f"| {_fmt_pct(bt.get('math'))} |"
        )
    lines.append("")

    # 7. Per-Document Diagnostic Breakdown Appendix
    per_doc = scores.get("per_doc_scores") or {}
    has_doc_rows = any(v for v in per_doc.values())
    if has_doc_rows:
        lines.append("## 7. Per-Document Diagnostic Breakdown")
        lines.append("")
        lines.append("| Engine | Doc | Specialty | Status | Text Sim% | Checks% | TEDS-lite% | Math% | Ref% | VLM Judge% |")
        lines.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|")
        for row in active_rows:
            eid = row["engine_id"]
            for d in per_doc.get(eid, []):
                if d.get("skipped"):
                    status = "skipped"
                elif d.get("failed_or_empty"):
                    status = "fail/empty"
                else:
                    status = "ok"
                chk_str = (
                    f"{_fmt_pct(d.get('check_pass_rate'))} ({d.get('check_passed', 0)}/{d.get('check_total', 0)})"
                    if d.get("check_pass_rate") is not None and d.get("check_total")
                    else _fmt_pct(d.get("check_pass_rate"))
                )
                lines.append(
                    f"| `{_md_escape(eid)}` "
                    f"| `{_md_escape(d.get('slug', ''))}` "
                    f"| `{_md_escape(d.get('specialty', ''))}` "
                    f"| {status} "
                    f"| {_fmt_pct(d.get('text_sim'))} "
                    f"| {chk_str} "
                    f"| {_fmt_pct(d.get('teds_lite'))} "
                    f"| {_fmt_pct(d.get('math_score'))} "
                    f"| {_fmt_pct(d.get('ref_score'))} "
                    f"| {_fmt_pct(d.get('vlm_judge_norm'))} |"
                )
        lines.append("")

    return "\n".join(lines)
