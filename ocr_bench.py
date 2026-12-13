#!/usr/bin/env python3
"""
ocr-bench — Independent local benchmark for PDF-to-Markdown and OCR engines.

Usage:
  python ocr_bench.py run --corpus ./corpus --engines pymupdf4llm,docling,deepseek-ocr
  python ocr_bench.py score --run ./results/<run-id> --corpus ./corpus [--judge]
  python ocr_bench.py report --run ./results/<run-id>
  python ocr_bench.py report --html
  python ocr_bench.py evals list|add|update|validate|rebuild
  python ocr_bench.py list-engines

Installed (`pip install -e .`): the `ocr-bench` console command is equivalent.
All paths come from CLI flags or environment variables with relative defaults.
"""

from __future__ import annotations

__version__ = "0.1.0"

import argparse
import hashlib
import json
import os
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except (AttributeError, OSError):
    pass

from engines import ENGINES
from engines.base import (
    DocSpec,
    EngineRunResult,
    RunConfig,
    parse_page_range,
    prepare_doc_pdf,
    query_hardware_info,
)
from scoring.evals import (
    EvalError,
    add_eval,
    collect_problems,
    list_lines,
    load_registry,
    rebuild,
    update_eval,
    write_interactive_report,
)
from scoring.judge import DEFAULT_JUDGE_MODEL, judge_doc
from scoring.metrics import (
    compute_cer,
    compute_ned,
    compute_reference_score,
    compute_teds_lite,
    compute_wer,
    evaluate_checks,
)
from scoring.report import aggregate_scores, render_markdown_report


# ---- Contender Registry -----------------------------------------------------

CONTENDERS: Dict[str, Dict[str, Any]] = {
    "pymupdf4llm": {
        "id": "pymupdf4llm",
        "engine": "pymupdf4llm",
        "display": "PyMuPDF4LLM (CPU baseline)",
        "backend": "pymupdf4llm-cpu",
        "notes": "Born-digital text-layer baseline; CPU-only; expected ~0 on image-only PDFs.",
    },
    "docling": {
        "id": "docling",
        "engine": "docling",
        "display": "Docling Standard",
        "backend": "docling-standard",
        "notes": "IBM Docling standard layout + TableFormer + OCR pipeline.",
    },
    "granite-docling": {
        "id": "granite-docling",
        "engine": "granite-docling",
        "display": "Granite-Docling V2 2B",
        "backend": "docling-vlm",
        "hf_model": "ibm-granite/granite-docling-v2-2b",
        "notes": "IBM Granite Docling V2 2B (DocLang) via Docling VLM pipeline. See docs for V2 2B vs V1 258M.",
    },
    "granite-docling-258m": {
        "id": "granite-docling-258m",
        "engine": "granite-docling",
        "display": "Granite-Docling 258M (V1)",
        "backend": "docling-vlm",
        "hf_model": "ibm-granite/granite-docling-258M",
        "notes": "Compact IBM Granite-Docling V1 258M (DocTags) via Docling VLM pipeline.",
    },
    "mineru": {
        "id": "mineru",
        "engine": "mineru",
        "display": "MinerU 2.5",
        "backend": "mineru-pipeline",
        "mineru_backend": "pipeline",
        "notes": "OpenDataLab MinerU 2.5 (pipeline or vlm-transformers backend via --mineru-backend; CLI reloads per doc).",
    },
    "marker": {
        "id": "marker",
        "engine": "marker",
        "display": "Marker (Surya)",
        "backend": "marker-surya",
        "notes": "Datalab marker-pdf powered by Surya OCR & layout models.",
    },
    "paddleocr": {
        "id": "paddleocr",
        "engine": "paddleocr",
        "display": "PaddleOCR PP-StructureV3",
        "backend": "paddleocr-ppstructurev3",
        "notes": "PaddleOCR v3 PP-StructureV3 multi-stage document parsing pipeline.",
    },
    "deepseek-ocr": {
        "id": "deepseek-ocr",
        "engine": "deepseek-ocr",
        "display": "DeepSeek-OCR (Ollama)",
        "backend": "ollama:deepseek-ocr:latest",
        "ollama_model": "deepseek-ocr:latest",
        "notes": "Renders PDF pages to PNG and prompts local Ollama deepseek-ocr:latest.",
    },
    "grobid": {
        "id": "grobid",
        "engine": "grobid",
        "display": "GROBID (Science Refs)",
        "backend": "grobid-http",
        "notes": "Scholarly metadata/references only; gracefully skipped on non-science docs.",
    },
}

DEFAULT_ENGINE_LIST = [
    "pymupdf4llm",
    "docling",
    "granite-docling",
    "mineru",
    "marker",
    "paddleocr",
    "deepseek-ocr",
    "grobid",
]

SMOKE_ENGINE_LIST = ["pymupdf4llm", "docling"]
SMOKE_MAX_DOCS = 3


def default_device() -> str:
    if sys.platform == "darwin" and platform.machine() == "arm64":
        return "mps"
    return "cuda"


# ---- Corpus Loading ---------------------------------------------------------

def load_corpus(
    corpus_dir: Path,
    include_synthetic: bool = True,
    checks_dir: Optional[Path] = None,
) -> tuple[List[DocSpec], str]:
    """Load DocSpecs from corpus-manifest.json under corpus_dir."""
    manifest_path = corpus_dir / "corpus-manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"corpus-manifest.json not found in {corpus_dir}")

    raw_bytes = manifest_path.read_bytes()
    manifest_sha = hashlib.sha256(raw_bytes).hexdigest()
    manifest = json.loads(raw_bytes.decode("utf-8"))

    repo_checks_dir = Path(__file__).resolve().parent / "checks"
    docs: List[DocSpec] = []

    def _resolve_checks_path(item: Dict[str, Any]) -> Optional[Path]:
        slug = item["slug"]
        if checks_dir is not None:
            cand = checks_dir / f"{slug}.jsonl"
            return cand if cand.is_file() else None
        # Prefer repo-local checks/ (kept up-to-date in git without mutating permanent corpus dir)
        repo_cand = repo_checks_dir / f"{slug}.jsonl"
        if repo_cand.is_file():
            return repo_cand
        chk_rel = item.get("checks_relpath")
        corpus_cand = (corpus_dir / chk_rel) if chk_rel else (corpus_dir / "checks" / f"{slug}.jsonl")
        return corpus_cand if corpus_cand.is_file() else None

    def _to_doc(item: Dict[str, Any], is_synth: bool) -> DocSpec:
        pdf_rel = item.get("pdf_relpath") or f"pdfs/{item['slug']}.pdf"
        gt_rel = item.get("gt_relpath")
        gt_path = (corpus_dir / gt_rel) if gt_rel else None
        if gt_path and not gt_path.is_file():
            gt_path = None
        return DocSpec(
            slug=item["slug"],
            pdf_path=corpus_dir / pdf_rel,
            specialty=item["specialty"],
            tags=list(item.get("tags") or []),
            page_count=int(item.get("page_count", 1)),
            page_range=item.get("page_range"),
            has_text_layer=bool(item.get("has_text_layer", True)),
            raw_text_layer_garbled=bool(item.get("raw_text_layer_garbled", False)),
            image_ratio=float(item.get("image_ratio", 0.0)),
            bytes=int(item.get("bytes", 0)),
            sha256=str(item.get("sha256", "")),
            source=str(item.get("source", "local-downloads")),
            is_synthetic=is_synth,
            synthetic_dpi=item.get("synthetic_dpi"),
            source_slug=(item.get("source_slugs") or [None])[0],
            gt_text_path=gt_path,
            checks_path=_resolve_checks_path(item),
        )

    for item in manifest.get("docs", []):
        docs.append(_to_doc(item, is_synth=False))
    if include_synthetic:
        for item in manifest.get("synthetic_docs", []):
            docs.append(_to_doc(item, is_synth=True))
    return docs, manifest_sha


def _extract_born_digital_text(doc: DocSpec) -> str:
    """Extract clean reference text layer from a born-digital PDF (respecting page_range)."""
    import pymupdf

    pdf = pymupdf.open(str(doc.pdf_path))
    pages = parse_page_range(doc.page_range, len(pdf)) if doc.page_range else list(range(len(pdf)))
    parts = [(pdf[p].get_text("text") or "") for p in pages]
    pdf.close()
    return "\n\n".join(parts)


def _load_checks(checks_path: Optional[Path]) -> List[Dict[str, Any]]:
    if not checks_path or not checks_path.is_file():
        return []
    out: List[Dict[str, Any]] = []
    for line in checks_path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s:
            continue
        out.append(json.loads(s))
    return out


def _page_index_map(spec_doc: DocSpec) -> Dict[int, int]:
    """Map 1-indexed original PDF page number -> 0-indexed page index in the converted PDF."""
    if not spec_doc.page_range:
        return {p: p - 1 for p in range(1, max(1, spec_doc.page_count) + 1)}
    orig_zero = parse_page_range(spec_doc.page_range, max(1, spec_doc.page_count))
    return {orig_p + 1: slice_idx for slice_idx, orig_p in enumerate(orig_zero)}


def pages_for_unit_checks(
    references_only: bool,
    page_texts: Optional[List[str]],
    force_document: bool,
    page_count: int,
) -> Optional[List[str]]:
    """Page texts to score unit checks against.

    `None` means the engine wrote no page split, so checks use the whole document.
    A references-only extract is not the document. With no page split, its checks
    fail closed on empty pages (including `absent`) unless document scope was forced.
    """
    if force_document:
        return None
    if page_texts is not None:
        return page_texts
    if references_only:
        return [""] * max(int(page_count or 0), 1)
    return None


def _load_page_texts(run_dir: Path, drec: Dict[str, Any]) -> Optional[List[str]]:
    rel = drec.get("output_pages_relpath")
    if not rel:
        md_rel = drec.get("output_md_relpath")
        if md_rel:
            cand = (run_dir / md_rel).with_suffix(".pages.json")
            if cand.is_file():
                rel = str(cand.relative_to(run_dir))
    if not rel:
        return None
    p = run_dir / rel
    if not p.is_file():
        return None
    try:
        obj = json.loads(p.read_text(encoding="utf-8", errors="replace"))
        pages = obj.get("pages")
        if isinstance(pages, list):
            return [str(pg or "") for pg in pages]
    except Exception:
        return None
    return None


def _resolved_mineru_backend(engine_results: List[Any], cfg: RunConfig) -> str:
    """Backend the MinerU runner actually used, read from its doc metadata or engine backend."""
    for eng in engine_results:
        rec = eng.to_dict() if hasattr(eng, "to_dict") else eng
        if rec.get("family") != "mineru" and rec.get("engine_id") != "mineru":
            continue
        for drec in rec.get("docs") or []:
            backend = (drec.get("metadata") or {}).get("backend")
            if backend:
                return str(backend)
        backend = str(rec.get("backend") or "")
        if backend.startswith("mineru-"):
            return backend[len("mineru-"):]
    return cfg.mineru_backend or CONTENDERS["mineru"]["mineru_backend"]


_STORED_JUDGE_KEYS = frozenset({
    "local_vlm", "pages_judged", "norm_0_to_1", "mean_1_to_5", "judge_failed", "source", "error",
})


def load_stored_judge_results(scores_path: Path) -> Dict[tuple, Dict[str, Any]]:
    """Map (engine_id, slug) -> stored judge fields from an earlier scores.json."""
    prior = json.loads(scores_path.read_text(encoding="utf-8"))
    out: Dict[tuple, Dict[str, Any]] = {}
    for eid, docs in (prior.get("per_doc_scores") or {}).items():
        for d in docs:
            if d.get("skipped") or d.get("vlm_judge_norm") is None:
                continue
            judge = d.get("vlm_judge")
            if isinstance(judge, dict):
                # Keep the fields the scorer records. Drop anything else stored alongside them.
                judge = {k: v for k, v in judge.items() if k in _STORED_JUDGE_KEYS}
            out[(eid, d["slug"])] = {"vlm_judge_norm": d["vlm_judge_norm"], "vlm_judge": judge}
    return out


def _write_results_json(
    out_json: Path,
    run_id: str,
    cfg: RunConfig,
    manifest_sha: str,
    doc_count: int,
    hardware: Dict[str, Any],
    engine_results: List[Any],
) -> None:
    payload = {
        "schema_version": 1,
        "ocr_bench_version": __version__,
        "run_id": run_id,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "offline_mode": cfg.offline,
        "corpus_manifest_sha256": manifest_sha,
        "doc_count": doc_count,
        "hardware": hardware,
        "config": {
            "device": cfg.device,
            "timeout_sec": cfg.timeout_sec,
            "offline": cfg.offline,
            "mineru_backend": _resolved_mineru_backend(engine_results, cfg),
            "granite_model": cfg.granite_model or "ibm-granite/granite-docling-v2-2b",
            "granite_backend_requested": cfg.granite_backend,
            "mineru_per_page": cfg.mineru_per_page,
            "deepseek_model": cfg.deepseek_model or "deepseek-ocr:latest",
        },
        "engines": [r.to_dict() if hasattr(r, "to_dict") else r for r in engine_results],
    }
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


# ---- Subcommands ------------------------------------------------------------

def apply_smoke_defaults(args: argparse.Namespace) -> bool:
    """Apply quick smoke-test run defaults. Returns True when smoke mode is active."""
    if not getattr(args, "smoke", False):
        return False
    if args.max_docs is None:
        args.max_docs = SMOKE_MAX_DOCS
    if args.engines == ",".join(DEFAULT_ENGINE_LIST):
        args.engines = ",".join(SMOKE_ENGINE_LIST)
    if not args.no_synthetic:
        args.no_synthetic = True
    return True


def cmd_run(args: argparse.Namespace) -> int:
    corpus_dir = Path(args.corpus)
    results_dir = Path(args.results)
    tmp_dir = Path(args.tmp)
    venvs_dir = Path(args.venvs) if args.venvs else (tmp_dir / "venvs")

    if apply_smoke_defaults(args):
        if args.run_id is None:
            args.run_id = datetime.now(timezone.utc).strftime("%Y%m%d-smoke")
        print(
            f"Smoke test: first {args.max_docs} corpus doc(s), engines={args.engines}, "
            "synthetic stress set skipped.",
            file=sys.stderr,
        )

    run_id = args.run_id or datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    docs, manifest_sha = load_corpus(corpus_dir, include_synthetic=not args.no_synthetic)

    if args.docs:
        wanted = {s.strip() for s in args.docs.split(",") if s.strip()}
        docs = [d for d in docs if d.slug in wanted]
    if args.max_docs:
        docs = docs[: args.max_docs]
    if not docs:
        print("ERROR: no matching documents selected.", file=sys.stderr)
        return 2

    engine_ids = [e.strip() for e in args.engines.split(",") if e.strip()]
    for eid in engine_ids:
        if eid not in CONTENDERS:
            print(f"ERROR: unknown engine '{eid}'. Use `list-engines` to see options.", file=sys.stderr)
            return 2

    cfg = RunConfig(
        corpus_dir=corpus_dir,
        results_dir=results_dir,
        run_id=run_id,
        venvs_dir=venvs_dir,
        tmp_dir=tmp_dir,
        timeout_sec=args.timeout,
        device=args.device,
        offline=not args.online,
        ollama_url=args.ollama_url,
        grobid_url=args.grobid_url,
        deepseek_model=args.deepseek_model,
        granite_model=args.granite_model,
        granite_backend=args.granite_backend,
        mineru_backend=args.mineru_backend,
        mineru_per_page=args.mineru_per_page,
        include_synthetic=not args.no_synthetic,
    )

    run_dir = results_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    out_json = run_dir / "results.json"
    hardware = query_hardware_info()

    engine_results: List[Any] = []
    if getattr(args, "merge", False) and out_json.is_file():
        try:
            prev = json.loads(out_json.read_text(encoding="utf-8"))
            existing_dicts = prev.get("engines") or []
            engine_results = [e for e in existing_dicts if e.get("engine_id") not in set(engine_ids)]
        except Exception:
            engine_results = []

    def _serialize_engines(items: List[Any]) -> List[Dict[str, Any]]:
        return [r.to_dict() if hasattr(r, "to_dict") else r for r in items]

    try:
        for eid in engine_ids:
            entry = dict(CONTENDERS[eid])
            eng = ENGINES[entry["engine"]]
            res = eng.run(entry, docs, cfg)
            engine_results.append(res)
            _write_results_json(out_json, run_id, cfg, manifest_sha, len(docs), hardware, _serialize_engines(engine_results))
    finally:
        if engine_results:
            _write_results_json(out_json, run_id, cfg, manifest_sha, len(docs), hardware, _serialize_engines(engine_results))

    print(f"\nWrote run results -> {out_json}")
    return 0


def cmd_score(args: argparse.Namespace) -> int:
    run_dir = Path(args.run)
    results_path = run_dir / "results.json"
    if not results_path.is_file():
        print(f"ERROR: results.json not found in {run_dir}", file=sys.stderr)
        return 2

    run_results = json.loads(results_path.read_text(encoding="utf-8"))
    corpus_dir = Path(args.corpus)
    checks_dir = Path(args.checks_dir) if getattr(args, "checks_dir", None) else None
    tmp_dir = Path(getattr(args, "tmp", None) or os.environ.get("OCR_BENCH_TMP", "./tmp"))
    docs, _ = load_corpus(corpus_dir, include_synthetic=True, checks_dir=checks_dir)
    doc_by_slug = {d.slug: d for d in docs}
    judge_from = Path(args.judge_from) if getattr(args, "judge_from", None) else None
    stored_judge = load_stored_judge_results(judge_from) if judge_from else {}

    ref_text_cache: Dict[str, Optional[str]] = {}
    checks_cache: Dict[str, List[Dict[str, Any]]] = {}
    doc_scores_by_engine: Dict[str, List[Dict[str, Any]]] = {}

    for eng in run_results.get("engines", []):
        eid = eng["engine_id"]
        eng_doc_scores: List[Dict[str, Any]] = []

        for drec in eng.get("docs", []):
            slug = drec["slug"]
            spec_doc = doc_by_slug.get(slug)
            if drec.get("skipped") or not spec_doc:
                eng_doc_scores.append({
                    "slug": slug,
                    "specialty": drec.get("specialty", ""),
                    "is_synthetic": bool(drec.get("is_synthetic", False)),
                    "skipped": True,
                })
                continue

            md_rel = drec.get("output_md_relpath")
            md_path = (run_dir / md_rel) if md_rel else None
            md_text = md_path.read_text(encoding="utf-8", errors="replace") if (md_path and md_path.is_file()) else ""
            page_texts = _load_page_texts(run_dir, drec)
            whole_doc = args.check_scope == "document"
            failed_or_empty = bool(drec.get("exit_status", 0) != 0 or drec.get("timed_out") or drec.get("empty_output"))

            # Ground-truth text (synthetic .gt.txt OR clean non-garbled born-digital text layer)
            if slug not in ref_text_cache:
                if spec_doc.is_synthetic and spec_doc.gt_text_path and spec_doc.gt_text_path.is_file():
                    ref_text_cache[slug] = spec_doc.gt_text_path.read_text(encoding="utf-8", errors="replace")
                elif (
                    (not spec_doc.is_synthetic)
                    and spec_doc.has_text_layer
                    and (not spec_doc.raw_text_layer_garbled)
                    and spec_doc.pdf_path.is_file()
                ):
                    ref_text_cache[slug] = _extract_born_digital_text(spec_doc)
                else:
                    ref_text_cache[slug] = None
            ref_text = ref_text_cache[slug]

            ned = cer = wer = text_sim = None
            if ref_text is not None:
                if failed_or_empty or not md_text.strip():
                    ned, cer, wer, text_sim = 1.0, 1.0, 1.0, 0.0
                else:
                    ned = compute_ned(md_text, ref_text)
                    cer = compute_cer(md_text, ref_text)
                    wer = compute_wer(md_text, ref_text)
                    text_sim = round(max(0.0, 1.0 - ned), 4)

            # Page-scoped unit checks (olmOCR-Bench style)
            if slug not in checks_cache:
                checks_cache[slug] = _load_checks(spec_doc.checks_path)
            checks = checks_cache[slug]
            # --check-scope document drops each check's page so every engine is scored against the
            # whole document (the sensitivity run in docs/METHODOLOGY.md). The judge keeps the pages.
            scored_checks = [{k: v for k, v in c.items() if k != "page"} for c in checks] if whole_doc else checks
            check_pages = pages_for_unit_checks(
                bool(eng.get("references_only")),
                page_texts,
                whole_doc,
                int(drec.get("pages_processed") or spec_doc.page_count or 0),
            )
            p_map = _page_index_map(spec_doc)
            check_eval = (
                evaluate_checks(
                    md_text,
                    scored_checks,
                    page_texts=check_pages,
                    failed_or_empty=failed_or_empty,
                    page_index_map=p_map,
                )
                if checks
                else None
            )

            # TEDS-lite only when explicit ground-truth tables exist in checks (`type: "table"`)
            gt_table_checks = [c for c in scored_checks if str(c.get("type", "")).lower() == "table" and c.get("gt_table")]
            if gt_table_checks:
                if failed_or_empty:
                    teds_lite, teds_s = 0.0, 0.0
                else:
                    # Scope each table check to its page when page_texts exist
                    t_full_scores: List[float] = []
                    t_struct_scores: List[float] = []
                    by_page_gts: Dict[Optional[int], List[Any]] = {}
                    for tc in gt_table_checks:
                        by_page_gts.setdefault(tc.get("page"), []).append(tc["gt_table"])
                    for pg_no, gts in by_page_gts.items():
                        if pg_no is not None and check_pages is not None:
                            sidx = p_map.get(int(pg_no), -1)
                            scope = check_pages[sidx] if 0 <= sidx < len(check_pages) else ""
                        else:
                            scope = md_text
                        tf, ts = compute_teds_lite(scope, gts)
                        if tf is not None:
                            t_full_scores.append(tf)
                        if ts is not None:
                            t_struct_scores.append(ts)
                    teds_lite = round(sum(t_full_scores) / len(t_full_scores), 4) if t_full_scores else None
                    teds_s = round(sum(t_struct_scores) / len(t_struct_scores), 4) if t_struct_scores else None
            else:
                teds_lite, teds_s = None, None

            # Scholarly references (science docs)
            ref_eval = None
            if spec_doc.specialty == "science" and not spec_doc.is_synthetic and ref_text:
                ref_eval = compute_reference_score(md_text, ref_text)

            # Optional VLM judge: render checked page(s) from the SAME PDF subset the engine converted
            judge_res = None
            vlm_norm = None
            if (eid, slug) in stored_judge:
                judge_res = stored_judge[(eid, slug)]["vlm_judge"]
                vlm_norm = stored_judge[(eid, slug)]["vlm_judge_norm"]
            elif args.judge and not spec_doc.is_synthetic and spec_doc.pdf_path.is_file():
                checked_pages = sorted({
                    p_map[int(c["page"])]
                    for c in checks
                    if c.get("page") is not None and int(c["page"]) in p_map
                })
                if not checked_pages:
                    checked_pages = [0]

                pdf_for_judge, _, tmp_slice = prepare_doc_pdf(spec_doc, tmp_dir)
                try:
                    pages_lbl = ",".join(str(p + 1) for p in checked_pages)
                    print(f"  [judge] {eid} / {slug} (page(s) {pages_lbl})...", flush=True)
                    judge_res = judge_doc(
                        pdf_path=pdf_for_judge,
                        md_text=md_text,
                        chars_extracted=0 if failed_or_empty else int(drec.get("chars_extracted", 0)),
                        page_indices=checked_pages,
                        page_texts=page_texts,
                        ollama_url=args.ollama_url,
                        model=args.judge_model,
                    )
                    vlm_norm = judge_res.get("norm_0_to_1")
                    if vlm_norm is None:
                        vlm_norm = 0.0
                finally:
                    if tmp_slice:
                        try:
                            tmp_slice.unlink(missing_ok=True)
                        except Exception:
                            pass

            eng_doc_scores.append({
                "slug": slug,
                "specialty": spec_doc.specialty,
                "is_synthetic": spec_doc.is_synthetic,
                "synthetic_dpi": spec_doc.synthetic_dpi,
                "skipped": False,
                "failed_or_empty": failed_or_empty,
                "ned": ned,
                "text_sim": text_sim,
                "cer": cer,
                "wer": wer,
                "check_total": check_eval["total"] if check_eval else 0,
                "check_passed": check_eval["passed"] if check_eval else 0,
                "check_pass_rate": check_eval["pass_rate"] if check_eval else None,
                "check_by_type": check_eval["by_type"] if check_eval else {},
                "check_by_type_rates": check_eval["by_type_rates"] if check_eval else {},
                "check_scope": ("document" if whole_doc else check_eval["scope"]) if check_eval else None,
                "math_score": check_eval["math_score"] if check_eval else None,
                "teds_lite": teds_lite,
                "teds_s": teds_s,
                "ref_score": ref_eval["ref_score"] if ref_eval else None,
                "ref_count_recall": ref_eval["count_recall"] if ref_eval else None,
                "ref_anchor_fidelity": ref_eval["anchor_fidelity"] if ref_eval else None,
                "vlm_judge_norm": vlm_norm,
                "vlm_judge": judge_res,
            })

        doc_scores_by_engine[eid] = eng_doc_scores

    scores = aggregate_scores(run_results, doc_scores_by_engine)
    out_scores = run_dir / "scores.json"
    out_scores.write_text(json.dumps(scores, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote scores -> {out_scores}")
    return 0


def _eval_error(exc: Exception) -> int:
    print(f"ERROR: {exc}", file=sys.stderr)
    return 2


def cmd_report(args: argparse.Namespace) -> int:
    if args.html and args.run:
        print("ERROR: report --html reads the combined evals and does not take --run", file=sys.stderr)
        return 2
    if args.html:
        out_path = Path(args.out) if args.out else Path("results/interactive-report.html")
        json_out = Path(args.json_out) if args.json_out else Path("results/combined/report-data.json")
        try:
            write_interactive_report(Path.cwd(), out_path, json_out)
        except (EvalError, OSError, json.JSONDecodeError) as exc:
            return _eval_error(exc)
        print(f"Wrote {out_path}")
        print(f"Wrote {json_out}")
        return 0
    if not args.run:
        print("ERROR: report requires --run, or --html for the combined report", file=sys.stderr)
        return 2
    run_dir = Path(args.run)
    scores_path = run_dir / "scores.json"
    if not scores_path.is_file():
        print(f"ERROR: scores.json not found in {run_dir}. Run `ocr-bench score` first.", file=sys.stderr)
        return 2
    scores = json.loads(scores_path.read_text(encoding="utf-8"))
    md = render_markdown_report(scores)
    out_path = Path(args.out) if args.out else (run_dir / "report.md")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(md, encoding="utf-8")
    print(md)
    print(f"\nWrote report -> {out_path}", file=sys.stderr)
    return 0


def cmd_evals_list(_args: argparse.Namespace) -> int:
    root = Path.cwd()
    try:
        registry = load_registry(root)
    except EvalError as exc:
        return _eval_error(exc)
    for line in list_lines(root, registry):
        print(line)
    return 0


def cmd_evals_add(args: argparse.Namespace) -> int:
    try:
        eval_id = add_eval(Path.cwd(), args.run, args.target, args.label, notes=args.notes or "")
    except (EvalError, OSError, json.JSONDecodeError) as exc:
        return _eval_error(exc)
    print(f"registered {eval_id} target={args.target} label={args.label} run={args.run}")
    return 0


def cmd_evals_update(args: argparse.Namespace) -> int:
    engines = [part.strip() for part in args.engines.split(",") if part.strip()]
    try:
        eval_id = update_eval(Path.cwd(), args.run, engines, Path(args.from_scores))
    except (EvalError, OSError, json.JSONDecodeError) as exc:
        return _eval_error(exc)
    print(f"updated {eval_id} engines={','.join(engines)}")
    return 0


def cmd_evals_validate(_args: argparse.Namespace) -> int:
    problems = collect_problems(Path.cwd())
    if problems:
        for problem in problems:
            print(problem, file=sys.stderr)
        return 1
    print("ok")
    return 0


def cmd_evals_rebuild(_args: argparse.Namespace) -> int:
    try:
        rebuild(Path.cwd())
    except (EvalError, OSError, json.JSONDecodeError) as exc:
        return _eval_error(exc)
    print("wrote results/combined/leaderboard.json")
    print("wrote results/combined/SCORESHEET.md")
    return 0


def cmd_list_engines(_args: argparse.Namespace) -> int:
    print(f"{'Engine ID':22s} | {'Display':28s} | Notes")
    print("-" * 100)
    for eid, info in CONTENDERS.items():
        print(f"{eid:22s} | {info['display']:28s} | {info['notes']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="ocr-bench",
        description="Independent local benchmarking harness for PDF-to-Markdown and OCR engines.",
    )
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = ap.add_subparsers(dest="command", required=True)

    # run
    p_run = sub.add_parser("run", help="Run selected OCR engines over the corpus")
    p_run.add_argument("--corpus", default=os.environ.get("OCR_BENCH_CORPUS", "./corpus"))
    p_run.add_argument("--results", default=os.environ.get("OCR_BENCH_RESULTS", "./results"))
    p_run.add_argument(
        "--venvs",
        default=os.environ.get("OCR_BENCH_VENVS"),
        help="Directory holding per-engine venvs (default: <tmp>/venvs)",
    )
    p_run.add_argument("--tmp", default=os.environ.get("OCR_BENCH_TMP", "./tmp"))
    p_run.add_argument("--run-id", default=None)
    p_run.add_argument("--engines", default=",".join(DEFAULT_ENGINE_LIST))
    p_run.add_argument("--docs", default=None, help="Comma-separated subset of doc slugs")
    p_run.add_argument("--max-docs", type=int, default=None)
    p_run.add_argument(
        "--smoke",
        action="store_true",
        help=(
            "Quick hardware check: first 3 corpus docs (override with --max-docs), "
            "engines pymupdf4llm,docling unless --engines is set, skips synthetic stress docs"
        ),
    )
    p_run.add_argument("--no-synthetic", action="store_true")
    p_run.add_argument("--timeout", type=int, default=900, help="Per-doc timeout in seconds")
    p_run.add_argument(
        "--device",
        default=default_device(),
        choices=["cuda", "mps", "cpu"],
        help="Accelerator for torch engines (default: mps on Apple Silicon, else cuda)",
    )
    p_run.add_argument("--online", action="store_true", help="Allow HF Hub downloads (default is OFFLINE)")
    p_run.add_argument("--ollama-url", default=os.environ.get("OCR_BENCH_OLLAMA_URL", "http://127.0.0.1:11434"))
    p_run.add_argument("--grobid-url", default=os.environ.get("OCR_BENCH_GROBID_URL", "http://127.0.0.1:8070"))
    p_run.add_argument("--deepseek-model", default=None, help="Override Ollama model for deepseek-ocr")
    p_run.add_argument("--granite-model", default=None, help="Override HF model ID for granite-docling")
    p_run.add_argument(
        "--granite-backend",
        default="auto",
        choices=["auto", "mlx", "transformers"],
        help="Granite-Docling inference backend (auto: mlx on Apple Silicon when mlx-vlm is installed)",
    )
    p_run.add_argument("--mineru-backend", default=None, choices=["pipeline", "vlm-transformers"])
    p_run.add_argument(
        "--mineru-per-page",
        action="store_true",
        help="Run the MinerU CLI once per page so per-page checks apply (slower: models reload per page)",
    )
    p_run.add_argument("--merge", action="store_true", help="Merge into existing results.json for the same run-id")
    p_run.set_defaults(func=cmd_run)

    # score
    p_score = sub.add_parser("score", help="Score a completed run into scores.json")
    p_score.add_argument("--run", required=True, help="Path to results/<run-id> directory")
    p_score.add_argument("--corpus", default=os.environ.get("OCR_BENCH_CORPUS", "./corpus"))
    p_score.add_argument("--checks-dir", default=None, help="Optional override directory for checks/<slug>.jsonl")
    p_score.add_argument("--tmp", default=os.environ.get("OCR_BENCH_TMP", "./tmp"))
    p_score.add_argument("--judge", action="store_true", help="Enable local Ollama vision judge (gemma4:26b)")
    p_score.add_argument("--judge-model", default=DEFAULT_JUDGE_MODEL)
    p_score.add_argument("--ollama-url", default=os.environ.get("OCR_BENCH_OLLAMA_URL", "http://127.0.0.1:11434"))
    p_score.add_argument(
        "--check-scope",
        default="auto",
        choices=["auto", "document"],
        help="auto: per page when the engine wrote page text, else whole document; document: whole document for all",
    )
    p_score.add_argument(
        "--judge-from",
        default=None,
        help="Reuse per-doc judge results from an earlier scores.json (no new judge calls for those docs)",
    )
    p_score.set_defaults(func=cmd_score)

    # report
    p_rep = sub.add_parser("report", help="Render a Markdown scoresheet or the offline HTML report")
    p_rep.add_argument("--run", default=None, help="Path to results/<run-id> (Markdown scoresheet)")
    p_rep.add_argument("--out", default=None, help="Output path (Markdown default: <run>/report.md; HTML default: results/interactive-report.html)")
    p_rep.add_argument("--html", action="store_true", help="Write the combined offline HTML report")
    p_rep.add_argument("--json-out", default=None, help="JSON the HTML embeds (default: results/combined/report-data.json)")
    p_rep.set_defaults(func=cmd_report)

    # evals
    p_evals = sub.add_parser("evals", help="Register runs by hardware target and rebuild the combined leaderboard")
    evals_sub = p_evals.add_subparsers(dest="evals_command", required=True)
    p_evals_list = evals_sub.add_parser("list", help="List registered evals")
    p_evals_list.set_defaults(func=cmd_evals_list)
    p_evals_add = evals_sub.add_parser("add", help="Register a run without rewriting its files")
    p_evals_add.add_argument("--run", required=True, help="results/<id>")
    p_evals_add.add_argument("--target", required=True, help="Hardware target id, for example rtx-5090-32gb")
    p_evals_add.add_argument("--label", required=True, help="Human label, for example 'RTX 5090 32 GB'")
    p_evals_add.add_argument("--notes", default="", help="Optional note stored on the eval")
    p_evals_add.set_defaults(func=cmd_evals_add)
    p_evals_upd = evals_sub.add_parser("update", help="Replace named engines in one registered run")
    p_evals_upd.add_argument("--run", required=True, help="results/<id>")
    p_evals_upd.add_argument("--engines", required=True, help="Comma-separated engine ids to replace")
    p_evals_upd.add_argument("--from", dest="from_scores", required=True, help="scores.json to copy those engines from")
    p_evals_upd.set_defaults(func=cmd_evals_update)
    p_evals_val = evals_sub.add_parser("validate", help="Check the registry, scores schema, manifest, and check snippets")
    p_evals_val.set_defaults(func=cmd_evals_validate)
    p_evals_reb = evals_sub.add_parser("rebuild", help="Write results/combined/leaderboard.json and SCORESHEET.md")
    p_evals_reb.set_defaults(func=cmd_evals_rebuild)

    # list-engines
    p_list = sub.add_parser("list-engines", help="List registered OCR engines")
    p_list.set_defaults(func=cmd_list_engines)

    return ap


def main(argv: Optional[List[str]] = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
