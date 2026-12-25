"""Sphinx configuration for factorset documentation."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import factorset  # noqa: E402

project = "factorset"
copyright = "2018-2026, Wenchao Zhang"
author = "Wenchao Zhang"
version = factorset.__version__
release = factorset.__version__

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
]

templates_path: list[str] = []
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]

html_theme = "sphinx_rtd_theme"
html_static_path: list[str] = []

autodoc_member_order = "bysource"
autodoc_typehints = "description"
