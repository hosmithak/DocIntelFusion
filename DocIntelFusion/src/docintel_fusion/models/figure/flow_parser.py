"""Parse architecture flow diagrams from figure OCR results."""

from __future__ import annotations

import re
from typing import Any


def _center(box: list) -> tuple[float, float]:
    xs = [p[0] for p in box]
    ys = [p[1] for p in box]
    return sum(xs) / len(xs), sum(ys) / len(ys)


def _clean_label(text: str) -> str:
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    text = re.sub(r"([A-Z])([A-Z][a-z])", r"\1 \2", text)
    text = re.sub(r"Datais", "Data is", text, flags=re.I)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _cluster_rows(items: list[dict], gap: float = 16.0) -> list[list[dict]]:
    if not items:
        return []
    sorted_items = sorted(items, key=lambda i: i["y"])
    rows: list[list[dict]] = [[sorted_items[0]]]
    for item in sorted_items[1:]:
        row_y = sum(i["y"] for i in rows[-1]) / len(rows[-1])
        if item["y"] - row_y <= gap:
            rows[-1].append(item)
        else:
            rows.append([item])
    return rows


def _cluster_columns(items: list[dict], gap: float = 130.0) -> list[list[dict]]:
    if not items:
        return []
    sorted_items = sorted(items, key=lambda i: i["x"])
    cols: list[list[dict]] = [[sorted_items[0]]]
    for item in sorted_items[1:]:
        if item["x"] - cols[-1][-1]["x"] > gap:
            cols.append([item])
        else:
            cols[-1].append(item)
    return cols


def _is_edge_row(row: list[dict]) -> bool:
    text = " ".join(i["text"] for i in row).lower()
    return any(k in text for k in ("pushed", "pulled", "arrow", "flow"))


def _expand_edge_label(label: str, target_node: str) -> str:
    label = _clean_label(label)
    target = _clean_label(target_node)
    lower = label.lower()
    if lower.endswith("to") and target:
        return f"{label} {target}"
    if lower.endswith("by") and target:
        return f"{label} {target}"
    return label


def _merge_adjacent_nodes(nodes: list[dict[str, str]]) -> list[dict[str, str]]:
    """Collapse duplicate OCR splits (e.g. Darwinbox + Darwinbox HRMS)."""
    if not nodes:
        return nodes
    merged: list[dict[str, str]] = []
    idx = 0
    while idx < len(nodes):
        label = nodes[idx]["label"]
        if idx + 1 < len(nodes):
            nxt = nodes[idx + 1]["label"]
            if label == nxt or label in nxt or nxt.startswith(label.split()[0]):
                pick = nxt if len(nxt) >= len(label) else label
                merged.append({"id": f"n{len(merged) + 1}", "label": pick})
                idx += 2
                continue
        merged.append({"id": f"n{len(merged) + 1}", "label": label})
        idx += 1
    return merged


def parse_architecture_flow(ocr_lines: list[tuple[list, str, float]]) -> dict[str, Any] | None:
    """
    Build nodes/edges from OCR on a horizontal architecture diagram.

    Each ocr line: (box, text, confidence)
    """
    if not ocr_lines:
        return None

    items: list[dict] = []
    for box, text, conf in ocr_lines:
        text = text.strip()
        if not text or conf < 0.5:
            continue
        cx, cy = _center(box)
        items.append({"text": text, "x": cx, "y": cy, "conf": conf})

    if len(items) < 4:
        return None

    rows = _cluster_rows(items)
    edge_items: list[dict] = []
    node_items: list[dict] = []

    for row in rows:
        if _is_edge_row(row):
            edge_items.extend(row)
        else:
            node_items.extend(row)

    columns = _cluster_columns(node_items)
    nodes: list[dict[str, str]] = []
    seen: set[str] = set()

    for col in columns:
        col.sort(key=lambda i: i["y"])
        parts: list[str] = []
        for item in col:
            cleaned = _clean_label(item["text"])
            if cleaned and cleaned not in parts:
                parts.append(cleaned)
        label = _clean_label(" ".join(parts))
        if len(label) < 2 or label in seen:
            continue
        seen.add(label)
        nodes.append({"id": f"n{len(nodes) + 1}", "label": label})

    nodes = _merge_adjacent_nodes(nodes)

    if len(nodes) < 2:
        return None

    edge_items.sort(key=lambda i: i["x"])
    edge_labels = [_clean_label(i["text"]) for i in edge_items]

    edges: list[dict[str, str]] = []
    for idx in range(len(nodes) - 1):
        label = edge_labels[idx] if idx < len(edge_labels) else ""
        label = _expand_edge_label(label, nodes[idx + 1]["label"])
        edges.append({"from": nodes[idx]["id"], "to": nodes[idx + 1]["id"], "label": label})

    return {"nodes": nodes, "edges": edges}
