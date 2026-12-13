"""MinerU 2.5 engine (isolated venv, pipeline or vlm-transformers backend).

MinerU runs via its CLI per PDF (`reloads_per_doc = True`), so each document
incurs model init and is reported as cold (warm latency is null rather than
mislabeling a reload as warm).
"""

from pathlib import Path
from typing import Any, Dict, List

from engines.base import DocSpec, Engine, RunConfig


class MinerUEngine(Engine):
    name = "mineru"
    venv_name = "mineru"
    runner_script = "mineru_runner.py"
    reloads_per_doc = True

    def _resolve_backend(self, entry: Dict[str, Any], cfg: RunConfig) -> str:
        return cfg.mineru_backend or entry.get("mineru_backend") or "pipeline"

    def effective_backend(self, entry: Dict[str, Any], cfg: RunConfig) -> str:
        return f"mineru-{self._resolve_backend(entry, cfg)}"

    def build_runner_args(
        self,
        entry: Dict[str, Any],
        pdf_path: Path,
        out_md_path: Path,
        doc: DocSpec,
        cfg: RunConfig,
    ) -> List[str]:
        backend = self._resolve_backend(entry, cfg)
        return [
            "--pdf", str(pdf_path),
            "--out", str(out_md_path),
            "--device", self.resolve_device(cfg),
            "--backend", backend,
            "--timeout", str(cfg.timeout_sec),
            *(["--per-page"] if cfg.mineru_per_page else []),
        ]
