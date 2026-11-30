"""Loads the integration's plain modules straight from their files, so the tests run without
Home Assistant installed (the package __init__ imports Home Assistant)."""

import importlib.util
import sys
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent / "custom_components" / "clockforge"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"clockforge_{name}", PACKAGE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


model = _load("model")
api = _load("api")
