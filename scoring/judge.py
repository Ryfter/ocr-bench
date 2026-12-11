"""Local multimodal LLM-as-a-judge harness (Ollama `gemma4:26b`, vision mode).

Deterministic: temperature=0, seed=42. Loads the rubric prompt from
`prompts/vlm_judge.txt`. Renders the exact checked page(s) from the converted
PDF and evaluates each page's extracted Markdown. On judge failure (HTTP/parse
error), assigns `norm_0_to_1 = 0.0` (rather than None) so a broken judge never
drops the 0.10 weight and outranks engines that scored low.
"""

from __future__ import annotations

import base64
import json
import re
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from engines.base import sanitize_paths

DEFAULT_JUDGE_MODEL = "gemma4:26b"
RUBRIC_DIMS = ("reading_order", "tables", "equations", "captions", "cheatsheet_fidelity")


def load_judge_prompt() -> str:
    prompt_path = Path(__file__).resolve().parent.parent / "prompts" / "vlm_judge.txt"
    return prompt_path.read_text(encoding="utf-8")


def render_page_png_b64(pdf_path: Path, page_idx: int = 0, dpi: int = 130) -> str:
    import pymupdf

    doc = pymupdf.open(str(pdf_path))
    pno = min(max(0, page_idx), len(doc) - 1)
    pix = doc[pno].get_pixmap(dpi=dpi)
    png_bytes = pix.tobytes("png")
    doc.close()
    return base64.b64encode(png_bytes).decode("ascii")


def _parse_judge_json(raw: str) -> Dict[str, Any]:
    s = (raw or "").strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", s)
    if m:
        s = m.group(1).strip()
    obj = json.loads(s)
    scores: Dict[str, Optional[float]] = {}
    for dim in RUBRIC_DIMS:
        val = obj.get(dim)
        if val is None:
            scores[dim] = None
        else:
            f = float(val)
            scores[dim] = min(5.0, max(1.0, f))
    valid_vals = [v for v in scores.values() if v is not None]
    mean_1_5 = round(sum(valid_vals) / len(valid_vals), 3) if valid_vals else None
    norm_0_1 = round((mean_1_5 - 1.0) / 4.0, 4) if mean_1_5 is not None else None
    # Note: intentionally omit free-text rationale from scores.json so copyrighted
    # page quotes cannot leak into webhook-safe JSON artifacts.
    return {
        "dimensions": scores,
        "mean_1_to_5": mean_1_5,
        "norm_0_to_1": norm_0_1,
    }


def judge_page_local_vlm(
    pdf_path: Path,
    md_text: str,
    page_idx: int = 0,
    ollama_url: str = "http://127.0.0.1:11434",
    model: str = DEFAULT_JUDGE_MODEL,
    timeout: int = 180,
) -> Dict[str, Any]:
    """Call local Ollama vision model with page image + that page's extracted Markdown."""
    img_b64 = render_page_png_b64(pdf_path, page_idx=page_idx, dpi=130)
    rubric = load_judge_prompt()
    excerpt = (md_text or "")[:6000]
    user_msg = f"{rubric}\n\n--- EXTRACTED MARKDOWN (page excerpt) ---\n{excerpt}\n"

    payload = {
        "model": model,
        "stream": False,
        "think": False,
        "format": "json",
        "options": {"temperature": 0, "seed": 42, "num_predict": 400},
        "messages": [
            {"role": "user", "content": user_msg, "images": [img_b64]},
        ],
    }
    req = urllib.request.Request(
        ollama_url.rstrip("/") + "/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    content = (data.get("message") or {}).get("content", "")
    parsed = _parse_judge_json(content)
    parsed["judge_model"] = model
    parsed["page"] = page_idx + 1
    return parsed


def judge_doc(
    pdf_path: Path,
    md_text: str,
    chars_extracted: int,
    page_idx: int = 0,
    page_indices: Optional[Sequence[int]] = None,
    page_texts: Optional[Sequence[str]] = None,
    ollama_url: str = "http://127.0.0.1:11434",
    model: str = DEFAULT_JUDGE_MODEL,
) -> Dict[str, Any]:
    """Run the local Ollama vision judge (default gemma4:26b) over the checked page(s).

    On any judge error or unparseable response, sets `norm_0_to_1 = 0.0` and `judge_failed = True`
    so the 0.10 judge weight remains shared across all engines in the run.
    """
    target_pages = list(dict.fromkeys(page_indices)) if page_indices else [page_idx]
    out: Dict[str, Any] = {
        "local_vlm": None,
        "pages_judged": [p + 1 for p in target_pages],
        "norm_0_to_1": 0.0,
        "mean_1_to_5": 1.0,
        "judge_failed": False,
        "source": "local_vlm",
    }

    # Short-circuit empty/failed outputs deterministically to 0.0 (never waste a VLM call)
    if chars_extracted < 20 or not (md_text or "").strip():
        out["norm_0_to_1"] = 0.0
        out["mean_1_to_5"] = 1.0
        out["source"] = "empty_output_zero"
        return out

    page_results: List[Dict[str, Any]] = []
    norms: List[float] = []
    means: List[float] = []
    errors: List[str] = []

    for pidx in target_pages:
        if page_texts is not None and 0 <= pidx < len(page_texts):
            pg_md = page_texts[pidx]
        else:
            pg_md = md_text
        if not (pg_md or "").strip():
            page_results.append({"page": pidx + 1, "norm_0_to_1": 0.0, "mean_1_to_5": 1.0, "source": "empty_page_zero"})
            norms.append(0.0)
            means.append(1.0)
            continue
        try:
            vlm = judge_page_local_vlm(
                pdf_path=pdf_path,
                md_text=pg_md,
                page_idx=pidx,
                ollama_url=ollama_url,
                model=model,
            )
            page_results.append(vlm)
            if vlm.get("norm_0_to_1") is None:
                out["judge_failed"] = True
                norms.append(0.0)
                means.append(1.0)
            else:
                norms.append(float(vlm["norm_0_to_1"]))
                means.append(float(vlm["mean_1_to_5"]))
        except Exception as e:
            out["judge_failed"] = True
            err_clean = sanitize_paths(str(e))[:200]
            errors.append(f"p{pidx + 1}: {err_clean}")
            page_results.append({"page": pidx + 1, "norm_0_to_1": 0.0, "mean_1_to_5": 1.0, "error": err_clean})
            norms.append(0.0)
            means.append(1.0)

    out["local_vlm"] = page_results[0] if len(page_results) == 1 else page_results
    out["norm_0_to_1"] = round(sum(norms) / len(norms), 4) if norms else 0.0
    out["mean_1_to_5"] = round(sum(means) / len(means), 3) if means else 1.0
    if errors:
        out["error"] = "; ".join(errors)[:200]
        out["source"] = "judge_error_zero"
    else:
        out["source"] = "local_vlm"
    return out
