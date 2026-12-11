"""IBM Docling standard pipeline engine."""

from engines.base import Engine


class DoclingEngine(Engine):
    name = "docling"
    venv_name = "docling"
    runner_script = "docling_runner.py"
