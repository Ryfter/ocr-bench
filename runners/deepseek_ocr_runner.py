#!/usr/bin/env python3
"""Standalone DeepSeek-OCR runner using local Ollama (`deepseek-ocr:latest`).

Renders each PDF page to PNG via PyMuPDF and sends it to the local Ollama HTTP
server (127.0.0.1) with deterministic sampling (temperature=0, seed=42).
"""
import argparse
import base64
import io
import json
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from runners._common import configure_utf8, run_worker_or_oneshot, write_markdown

OCR_PROMPT = "<|grounding|>Convert the document to markdown."


def ocr_page_ollama(ollama_url: str, model: str, png_b64: str, timeout: int = 300) -> str:
    endpoint = ollama_url.rstrip("/") + "/api/generate"
    payload = {
        "model": model,
        "prompt": OCR_PROMPT,
        "images": [png_b64],
        "stream": False,
        "options": {"temperature": 0, "seed": 42, "num_predict": 4096},
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return (data.get("response") or "").strip()


def main() -> None:
    configure_utf8()
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    ap.add_argument("--model", default="deepseek-ocr:latest")
    ap.add_argument("--dpi", type=int, default=150)
    ap.add_argument("--max-dim", type=int, default=1600)
    ap.add_argument("--worker", action="store_true")
    ap.add_argument("--timeout", type=int, default=None)
    args = ap.parse_args()

    state: Dict[str, Any] = {"pymupdf": None, "Image": None}

    def convert_one(pdf_path: str, out_path: str, timeout_sec: Optional[int]) -> Dict[str, Any]:
        if state["pymupdf"] is None:
            import pymupdf
            from PIL import Image

            state["pymupdf"] = pymupdf
            state["Image"] = Image

        pymupdf = state["pymupdf"]
        Image = state["Image"]
        per_page_timeout = min(300, timeout_sec) if timeout_sec else 300

        t0 = time.perf_counter()
        doc = pymupdf.open(pdf_path)
        pages = len(doc)
        md_parts = []
        for idx in range(pages):
            pix = doc[idx].get_pixmap(dpi=args.dpi)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            if max(img.width, img.height) > args.max_dim:
                img.thumbnail((args.max_dim, args.max_dim), Image.LANCZOS)
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            page_md = ocr_page_ollama(args.ollama_url, args.model, b64, timeout=per_page_timeout)
            md_parts.append(page_md)
        doc.close()
        md = "\n\n---\n\n".join(md_parts)
        elapsed = time.perf_counter() - t0
        chars = write_markdown(out_path, md, pages=md_parts)
        return {
            "ok": True,
            "pages": pages,
            "chars": chars,
            "elapsed_sec": round(elapsed, 3),
            "version": args.model,
            "backend": f"ollama:{args.model}",
            "metadata": {"dpi": args.dpi},
        }

    run_worker_or_oneshot(args, convert_one)


if __name__ == "__main__":
    main()
