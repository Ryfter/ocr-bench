#!/usr/bin/env python3
"""Standalone GROBID runner (scholarly references & metadata extraction only).

Posts a PDF to a local GROBID HTTP service (`/api/processReferences`),
converts extracted TEI-XML references to clean Markdown, and returns reference
counts in metadata.
"""
import argparse
import sys
import time
import urllib.request
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from runners._common import configure_utf8, run_worker_or_oneshot, write_markdown

TEI_NS = {"tei": "http://www.tei-c.org/ns/1.0"}


def _post_pdf(url: str, pdf_path: Path, timeout: int = 180) -> str:
    boundary = f"----ocrbench{uuid.uuid4().hex}"
    pdf_bytes = pdf_path.read_bytes()
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="input"; filename="{pdf_path.name}"\r\n'
        f"Content-Type: application/pdf\r\n\r\n"
    ).encode("utf-8") + pdf_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def tei_refs_to_markdown(tei_xml: str) -> tuple[str, int]:
    root = ET.fromstring(tei_xml)
    lines = ["## References", ""]
    count = 0
    for bibl in root.findall(".//tei:listBibl/tei:biblStruct", TEI_NS):
        count += 1
        surnames = [
            (el.text or "").strip()
            for el in bibl.findall(".//tei:author//tei:surname", TEI_NS)
            if (el.text or "").strip()
        ]
        title_el = bibl.find(".//tei:analytic/tei:title", TEI_NS) or bibl.find(".//tei:monogr/tei:title", TEI_NS)
        title = "".join(title_el.itertext()).strip() if title_el is not None else ""
        date_el = bibl.find(".//tei:imprint/tei:date", TEI_NS)
        year = (date_el.attrib.get("when", "")[:4] if date_el is not None else "") or (
            (date_el.text or "").strip()[:4] if date_el is not None else ""
        )
        author_str = ", ".join(surnames[:4]) + (" et al." if len(surnames) > 4 else "")
        parts = [p for p in (author_str, f"({year})" if year else "", title) if p]
        lines.append(f"{count}. " + " ".join(parts))
    return "\n".join(lines) + "\n", count


def main() -> None:
    configure_utf8()
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--grobid-url", default="http://127.0.0.1:8070")
    ap.add_argument("--worker", action="store_true")
    ap.add_argument("--timeout", type=int, default=None)
    args = ap.parse_args()

    def convert_one(pdf_path: str, out_path: str, timeout_sec: Optional[int]) -> Dict[str, Any]:
        import pymupdf

        pdf_p = Path(pdf_path)
        doc = pymupdf.open(str(pdf_p))
        pages = len(doc)
        doc.close()

        t0 = time.perf_counter()
        tei_xml = _post_pdf(
            args.grobid_url.rstrip("/") + "/api/processReferences",
            pdf_p,
            timeout=min(180, timeout_sec) if timeout_sec else 180,
        )
        md, ref_count = tei_refs_to_markdown(tei_xml)
        elapsed = time.perf_counter() - t0
        chars = write_markdown(out_path, md)
        return {
            "ok": True,
            "pages": pages,
            "chars": chars,
            "elapsed_sec": round(elapsed, 3),
            "version": "grobid-http",
            "backend": "grobid-references-only",
            "metadata": {"reference_count": ref_count, "references_only": True},
        }

    run_worker_or_oneshot(args, convert_one)


if __name__ == "__main__":
    main()
