"""PyMuPDF4LLM engine — fast CPU text-layer baseline."""

from engines.base import Engine, RunConfig


class PyMuPDF4LLMEngine(Engine):
    name = "pymupdf4llm"
    venv_name = "pymupdf4llm"
    runner_script = "pymupdf4llm_runner.py"

    def resolve_device(self, cfg: RunConfig) -> str:
        return "cpu"
