"""Base types for in-process framework backends."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AdapterResult:
    """Normalized output from any framework backend."""

    framework: str
    success: bool
    markdown: str = ""
    blocks: list[dict[str, Any]] = field(default_factory=list)
    tables: list[dict[str, Any]] = field(default_factory=list)
    figures: list[dict[str, Any]] = field(default_factory=list)
    layout_regions: list[dict[str, Any]] = field(default_factory=list)
    content_list: list[dict[str, Any]] = field(default_factory=list)
    document_graph: dict[str, Any] | None = None
    classify: str | None = None
    quality_flags: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
