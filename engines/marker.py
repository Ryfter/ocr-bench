"""Marker (`marker-pdf` / Surya OCR + layout) engine."""

from engines.base import Engine


class MarkerEngine(Engine):
    name = "marker"
    venv_name = "marker"
    runner_script = "marker_runner.py"
