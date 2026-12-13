"""GROBID engine — scholarly references & metadata extraction only.

Gracefully skips every non-`science` document so it is scored strictly on
scholarly reference extraction without penalizing general document parsing.
"""

import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from engines.base import DocSpec, Engine, RunConfig, find_venv_python


class GrobidEngine(Engine):
    name = "grobid"
    venv_name = "core"
    runner_script = "grobid_runner.py"
    references_only = True

    def supports_doc(self, doc: DocSpec) -> bool:
        return doc.specialty == "science" and not doc.is_synthetic

    def resolve_device(self, cfg: RunConfig) -> str:
        return "cpu"

    def resolve_python(self, cfg: RunConfig) -> Optional[Path]:
        found = find_venv_python(cfg.venvs_dir, self.venv_name)
        return found or Path(sys.executable)

    def is_available(self, cfg: RunConfig) -> Tuple[bool, str]:
        ok, info = super().is_available(cfg)
        if not ok:
            return (False, info)
        try:
            url = cfg.grobid_url.rstrip("/") + "/api/isalive"
            with urllib.request.urlopen(url, timeout=4) as resp:
                if resp.status == 200:
                    return (True, cfg.grobid_url)
            return (False, f"GROBID returned non-200 at {url}")
        except Exception as e:
            return (False, f"GROBID service unreachable at {cfg.grobid_url}: {e}")

    def build_worker_args(self, entry: Dict[str, Any], cfg: RunConfig) -> List[str]:
        return [
            "--worker",
            "--device", self.resolve_device(cfg),
            "--grobid-url", cfg.grobid_url,
            "--timeout", str(cfg.timeout_sec),
        ]

    def build_runner_args(
        self,
        entry: Dict[str, Any],
        pdf_path: Path,
        out_md_path: Path,
        doc: DocSpec,
        cfg: RunConfig,
    ) -> List[str]:
        return [
            "--pdf", str(pdf_path),
            "--out", str(out_md_path),
            "--device", self.resolve_device(cfg),
            "--grobid-url", cfg.grobid_url,
            "--timeout", str(cfg.timeout_sec),
        ]
