"""Monthly local-vs-cloud cost estimates from measured warm seconds per page."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence

DEFAULT_COST_ASSUMPTIONS: Dict[str, float] = {
    "pages_per_month": 10_000.0,
    "cloud_usd_per_1000_pages": 1.50,
    "system_watts": 250.0,
    "usd_per_kwh": 0.15,
}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def estimate_row_costs(
    warm_s_per_page: Optional[float],
    pages_per_month: float,
    cloud_usd_per_1000_pages: float,
    system_watts: float,
    usd_per_kwh: float,
) -> Dict[str, Optional[float]]:
    """Return processing time and cost breakdown for one engine row."""
    cloud = (pages_per_month / 1000.0) * cloud_usd_per_1000_pages
    if not _is_number(warm_s_per_page) or warm_s_per_page <= 0 or pages_per_month <= 0:
        return {
            "processing_hours": None,
            "local_electricity_usd": None,
            "cloud_usd": round(cloud, 4),
            "monthly_savings_usd": None,
            "annual_savings_usd": None,
        }
    seconds = float(pages_per_month) * float(warm_s_per_page)
    hours = seconds / 3600.0
    kwh = (float(system_watts) / 1000.0) * hours
    local = kwh * float(usd_per_kwh)
    savings = cloud - local
    return {
        "processing_hours": round(hours, 4),
        "local_electricity_usd": round(local, 4),
        "cloud_usd": round(cloud, 4),
        "monthly_savings_usd": round(savings, 4),
        "annual_savings_usd": round(savings * 12.0, 4),
    }


def compute_hardware_winners(
    rows: Sequence[Mapping[str, Any]],
    specialties: Sequence[str],
) -> List[Dict[str, Any]]:
    """Best overall and per-specialty engine on each hardware target."""
    by_target: Dict[str, List[Mapping[str, Any]]] = {}
    labels: Dict[str, str] = {}
    for row in rows:
        if row.get("not_run") or row.get("references_only"):
            continue
        tid = str(row.get("hardware_target") or "")
        if not tid:
            continue
        by_target.setdefault(tid, []).append(row)
        if row.get("label"):
            labels[tid] = str(row["label"])

    out: List[Dict[str, Any]] = []
    content_specs = [s for s in specialties if s not in ("degraded", "refs")]
    for tid in sorted(by_target):
        group = by_target[tid]
        overall_row = max(
            group,
            key=lambda r: float(r["overall_score"]) if _is_number(r.get("overall_score")) else -1e18,
        )
        spec_winners: Dict[str, Dict[str, Any]] = {}
        for spec in content_specs:
            best_row = None
            best_score = None
            for r in group:
                scores = r.get("specialty_scores") if isinstance(r.get("specialty_scores"), dict) else {}
                score = scores.get(spec)
                if not _is_number(score):
                    continue
                if best_score is None or float(score) > float(best_score):
                    best_row = r
                    best_score = score
            if best_row is not None:
                spec_winners[spec] = {
                    "engine_id": best_row.get("engine_id"),
                    "display": best_row.get("display") or best_row.get("engine_id"),
                    "score": best_score,
                }
        mem_kind = overall_row.get("mem_kind")
        mem_note = None
        if _is_number(overall_row.get("peak_vram_delta_mb")):
            mem_note = f"+{int(round(overall_row['peak_vram_delta_mb']))} MB VRAM delta"
        elif mem_kind == "unified-rss" and _is_number(overall_row.get("peak_mem_delta_mb")):
            mem_note = f"+{int(round(overall_row['peak_mem_delta_mb']))} MB RSS (unified memory)"

        out.append({
            "hardware_target": tid,
            "label": labels.get(tid) or tid,
            "overall": {
                "engine_id": overall_row.get("engine_id"),
                "display": overall_row.get("display") or overall_row.get("engine_id"),
                "overall_score": overall_row.get("overall_score"),
                "warm_s_per_page": overall_row.get("warm_s_per_page"),
                "mem_note": mem_note,
            },
            "specialty_winners": spec_winners,
        })
    return out