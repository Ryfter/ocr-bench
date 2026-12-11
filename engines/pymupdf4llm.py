"""PyMuPDF4LLM engine — fast CPU text-layer baseline."""

from engines.base import Engine


class PyMuPDF4LLMEngine(Engine):
    name = "pymupdf4llm"
    venv_name = "pymupdf4llm"
    runner_script = "pymupdf4llm_runner.py"
