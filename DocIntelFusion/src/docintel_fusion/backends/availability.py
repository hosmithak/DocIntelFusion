"""Check that framework packages are installed in DocIntelFusion's environment."""

from __future__ import annotations

import importlib
import importlib.util
from typing import Any

# pip package name → importable module
FRAMEWORK_PACKAGES: dict[str, str] = {
    "docling": "docling",
    "marker": "marker",
    "mineru": "mineru",
    "paddleocr": "paddleocr",
    "surya": "dococr",
}


def package_importable(module: str) -> bool:
    return importlib.util.find_spec(module) is not None


def framework_available(framework: str) -> bool:
    module = FRAMEWORK_PACKAGES.get(framework)
    return bool(module and package_importable(module))


def all_framework_status() -> dict[str, bool]:
    return {name: framework_available(name) for name in FRAMEWORK_PACKAGES}


def require_framework(framework: str) -> Any:
    module_name = FRAMEWORK_PACKAGES.get(framework)
    if not module_name or not package_importable(module_name):
        raise ImportError(
            f"{framework} is not installed. "
            f"Install DocIntel Fusion stacks: pip install 'docintel-fusion[stacks]'"
        )
    return importlib.import_module(module_name)
