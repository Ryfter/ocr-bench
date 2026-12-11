#!/usr/bin/env python3
"""Standalone MinerU 2.5 runner (invokes `mineru` CLI in its isolated venv).

Note: Because MinerU executes via its CLI per document (reloading models each
invocation), `MinerUEngine.reloads_per_doc = True` prevents misreporting CLI
reloads as warm latency. Enforces `--timeout` on the inner CLI subprocess and
pins `--source local` when `OCR_BENCH_OFFLINE=1`.

`--per-page` (opt-in, `ocr-bench run --mineru-per-page`) calls the legacy `mineru` CLI once
per page with `--start i --end i` so every page gets its own Markdown and per-page checks
apply. It needs a CLI whose `--help` lists `--start` and `--end`; otherwise, and for
`mineru-kit`, the runner converts the whole document and records why in metadata.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from runners._common import configure_utf8, get_scratch_root, run_worker_or_oneshot, write_markdown


def _extract_pages_from_content_list(tmp_out: Path, total_pages: int) -> Optional[List[str]]:
    # Flat `*_content_list.json` (items carry `page_idx`) first, then nested per-page variants.
    cl_files = sorted(tmp_out.rglob("*_content_list.json")) or sorted(tmp_out.rglob("*content_list*.json"))
    if not cl_files:
        return None
    try:
        items = json.loads(cl_files[0].read_text(encoding="utf-8", errors="replace"))
        if not isinstance(items, list):
            return None
        if items and all(isinstance(page, list) for page in items):
            nested: List[str] = []
            for page in items:
                buf: List[str] = []
                _collect_strings(page, buf)
                nested.append("\n\n".join(buf))
            return nested
        buckets: Dict[int, List[str]] = {i: [] for i in range(max(total_pages, 1))}
        for item in items:
            if not isinstance(item, dict):
                continue
            pidx = int(item.get("page_idx", 0))
            buckets.setdefault(pidx, [])
            if item.get("text"):
                buckets[pidx].append(str(item["text"]))
            elif item.get("table_body"):
                buckets[pidx].append(str(item["table_body"]))
            elif item.get("img_caption"):
                caps = item["img_caption"]
                if isinstance(caps, list):
                    buckets[pidx].extend(str(c) for c in caps)
                else:
                    buckets[pidx].append(str(caps))
        n = max(total_pages, max(buckets.keys(), default=0) + 1)
        return ["\n\n".join(buckets.get(i, [])) for i in range(n)]
    except Exception:
        return None


# MinerU 4 replaced `mineru -p/-b pipeline|vlm-transformers` with tiers.
# `pipeline` is the small-model tier; `vlm-transformers` is the MinerU2.5-Pro VLM tier.
_TIER_FOR_BACKEND = {
    "pipeline": "basic",
    "vlm-transformers": "standard",
    "flash": "flash",
    "basic": "basic",
    "standard": "standard",
    "advanced": "advanced",
}


def _mineru_major() -> int:
    try:
        import importlib.metadata as metadata

        return int(metadata.version("mineru").split(".", 1)[0])
    except Exception:
        return 0


def _kit_exe() -> Optional[Path]:
    name = "mineru-kit.exe" if sys.platform == "win32" else "mineru-kit"
    cand = Path(sys.executable).parent / name
    if cand.is_file() and _mineru_major() >= 4:
        return cand
    return None


def _collect_strings(node: Any, out: List[str], depth: int = 0) -> None:
    if depth > 14:
        return
    if isinstance(node, dict):
        for key in ("text", "table_body", "content"):
            val = node.get(key)
            if isinstance(val, str) and val.strip() and len(val) < 20000:
                out.append(val.strip())
        for key in ("img_caption", "table_caption"):
            caps = node.get(key)
            if isinstance(caps, list):
                out.extend(str(c).strip() for c in caps if str(c).strip())
            elif isinstance(caps, str) and caps.strip():
                out.append(caps.strip())
        for key, val in node.items():
            if key in {"image", "img", "img_path", "image_path"}:
                continue
            if isinstance(val, (dict, list)):
                _collect_strings(val, out, depth + 1)
    elif isinstance(node, list):
        for item in node:
            _collect_strings(item, out, depth + 1)


def _extract_pages(tmp_out: Path, total_pages: int) -> Optional[List[str]]:
    pages = _extract_pages_from_content_list(tmp_out, total_pages)
    if pages and any(part.strip() for part in pages):
        return pages
    for jf in sorted(tmp_out.rglob("*.json")):
        try:
            data = json.loads(jf.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue
        pdf_info = data.get("pdf_info") if isinstance(data, dict) else None
        if not isinstance(pdf_info, list) or not pdf_info:
            continue
        buckets: List[str] = []
        for page in pdf_info:
            buf: List[str] = []
            _collect_strings(page, buf)
            buckets.append("\n\n".join(buf))
        if any(buckets):
            return buckets
    return pages


def cli_supports_page_range(help_text: str) -> bool:
    return "--start" in help_text and "--end" in help_text


def probe_help(mineru_exe: Path) -> str:
    try:
        proc = subprocess.run(
            [str(mineru_exe), "--help"], capture_output=True, text=True, timeout=120, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return (proc.stdout or "") + (proc.stderr or "")


def _legacy_cmd(mineru_exe: Path, pdf_path: str, out_dir: Path, backend: str, device: str, offline: bool) -> List[str]:
    cmd = [str(mineru_exe), "-p", pdf_path, "-o", str(out_dir), "-b", backend, "-d", device]
    if offline:
        cmd.extend(["--source", "local"])
    return cmd


def _kit_cmd(kit: Path, pdf_path: str, tmp_out: Path, tier: str) -> List[str]:
    # mineru-kit defaults to local models. Never pass --remote.
    return [
        str(kit),
        "parse",
        pdf_path,
        "-o", str(tmp_out / "mineru.zip"),
        "--pages", "all",
        "--tier", tier,
        "--format", "zip",
    ]


def _run_whole_doc(cmd: List[str], tmp_out: Path, pages: int, timeout_sec: int) -> Tuple[str, Optional[List[str]]]:
    subprocess.run(cmd, check=True, stdout=sys.stderr, stderr=sys.stderr, timeout=timeout_sec)
    _unpack_outputs(tmp_out)
    md_files = sorted(tmp_out.rglob("*.md"))
    if not md_files:
        raise RuntimeError("mineru produced no .md output")
    md = md_files[0].read_text(encoding="utf-8", errors="replace")
    page_texts = _extract_pages(tmp_out, pages)
    if not page_texts or not any(part.strip() for part in page_texts):
        # The scorer then falls back to document-scoped checks (`check_scope: document`).
        print("mineru: no per-page text found in output; writing no .pages.json", file=sys.stderr)
        page_texts = None
    return md, page_texts


def run_per_page(
    mineru_exe: Path,
    pdf_path: str,
    pages: int,
    out_root: Path,
    backend: str,
    device: str,
    offline: bool,
    timeout_sec: int,
) -> List[str]:
    """One CLI call per page (0-indexed --start/--end). Returns each page's Markdown ('' if none)."""
    deadline = time.perf_counter() + timeout_sec
    page_texts: List[str] = []
    for idx in range(pages):
        remaining = deadline - time.perf_counter()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(cmd="mineru --per-page", timeout=timeout_sec)
        out_dir = out_root / f"p{idx:04d}"
        cmd = _legacy_cmd(mineru_exe, pdf_path, out_dir, backend, device, offline)
        cmd.extend(["--start", str(idx), "--end", str(idx)])
        subprocess.run(cmd, check=True, stdout=sys.stderr, stderr=sys.stderr, timeout=remaining)
        md_files = sorted(out_dir.rglob("*.md"))
        page_texts.append(md_files[0].read_text(encoding="utf-8", errors="replace").strip() if md_files else "")
    return page_texts


def _unpack_outputs(tmp_out: Path) -> None:
    for zpath in list(tmp_out.rglob("*.zip")):
        dest = zpath.with_suffix("")
        dest.mkdir(parents=True, exist_ok=True)
        shutil.unpack_archive(str(zpath), str(dest))


def main() -> None:
    configure_utf8()
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--backend", default="pipeline", choices=["pipeline", "vlm-transformers"])
    ap.add_argument("--per-page", action="store_true")
    ap.add_argument("--worker", action="store_true")
    ap.add_argument("--timeout", type=int, default=900)
    args = ap.parse_args()
    offline = os.environ.get("OCR_BENCH_OFFLINE") == "1"

    def per_page_plan(mineru_exe: Path, kit: Optional[Path]) -> Tuple[bool, str]:
        if not args.per_page:
            return False, ""
        if kit is not None:
            return False, "mineru-kit CLI: per-page mode not implemented; converted the whole document"
        if not cli_supports_page_range(probe_help(mineru_exe)):
            return False, "installed mineru CLI has no --start/--end; converted the whole document"
        return True, ""

    def convert_one(pdf_path: str, out_path: str, timeout_sec: Optional[int]) -> Dict[str, Any]:
        import importlib.metadata
        import pymupdf

        doc = pymupdf.open(pdf_path)
        pages = len(doc)
        doc.close()

        mineru_exe = Path(sys.executable).parent / ("mineru.exe" if sys.platform == "win32" else "mineru")
        if not mineru_exe.is_file():
            found = shutil.which("mineru")
            if not found:
                raise RuntimeError("mineru CLI executable not found in venv")
            mineru_exe = Path(found)
        kit = _kit_exe()
        tier = _TIER_FOR_BACKEND.get(args.backend, "basic")

        eff_timeout = timeout_sec or args.timeout or 900
        per_page, per_page_reason = per_page_plan(mineru_exe, kit)
        tmp_out = Path(tempfile.mkdtemp(prefix="mineru_out_", dir=get_scratch_root()))
        try:
            t0 = time.perf_counter()
            if per_page:
                page_texts = run_per_page(
                    mineru_exe, pdf_path, pages, tmp_out, args.backend, args.device, offline, eff_timeout
                )
                md = "\n\n".join(page_texts)
            else:
                if kit is not None:
                    cmd = _kit_cmd(kit, pdf_path, tmp_out, tier)
                else:
                    cmd = _legacy_cmd(mineru_exe, pdf_path, tmp_out, args.backend, args.device, offline)
                md, page_texts = _run_whole_doc(cmd, tmp_out, pages, eff_timeout)
            elapsed = time.perf_counter() - t0
            chars = write_markdown(out_path, md, pages=page_texts)
        finally:
            shutil.rmtree(tmp_out, ignore_errors=True)

        try:
            version = importlib.metadata.version("mineru")
        except Exception:
            version = ""

        return {
            "ok": True,
            "pages": pages,
            "chars": chars,
            "elapsed_sec": round(elapsed, 3),
            "version": version,
            "backend": f"mineru-{args.backend}",
            "device": "mineru-kit-default" if kit is not None else args.device,
            "metadata": {
                "backend": args.backend,
                "tier": tier if kit is not None else None,
                "cli": "mineru-kit" if kit is not None else "mineru",
                "page_split": page_texts is not None,
                "per_page": per_page,
                **({"per_page_reason": per_page_reason} if per_page_reason else {}),
            },
        }

    run_worker_or_oneshot(args, convert_one)


if __name__ == "__main__":
    main()
