"""Semantic validation for phones, emails, dates, IPs, and table rows."""

from __future__ import annotations

import re

from docintel_fusion.core.context import PipelineContext
from docintel_fusion.core.types import ExtractionBlock, ValidationResult
from docintel_fusion.interfaces.base import StageResult

_IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_EMAIL = re.compile(r"[\w.\-+]+@[\w.\-]+\.\w+")
_DATE = re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b\d{4}-\d{2}-\d{2}\b")
_URL = re.compile(r"https?://[\w\-\./?=&%#]+", re.I)
# Phone: area code + local number, or international prefix — not bare digit runs
_PHONE = re.compile(
    r"(?:\+?\d{1,3}[-.\s]?)?"
    r"(?:\(?\d{2,4}\)?[-.\s]?)"
    r"\d{3,4}[-.\s]?\d{3,4}(?:[-.\s]?\d{2,4})?"
)
_CURRENCY = re.compile(r"[$€£₹]\s?\d+(?:,\d{3})*(?:\.\d{2})?\b")
_FILENAME_TS = re.compile(r"\b\w+_Attendance-\d{4}-\d{2}-\d{2}-\d{2}\b", re.I)


def _overlaps(span: tuple[int, int], ranges: list[tuple[int, int]]) -> bool:
    start, end = span
    return any(not (end <= s or start >= e) for s, e in ranges)


def _ipv4_ranges(text: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in _IPV4.finditer(text)]


def _looks_like_phone(value: str) -> bool:
    if _IPV4.fullmatch(value.strip()):
        return False
    digits = re.sub(r"\D", "", value)
    if len(digits) < 7:
        return False
    # Reject filename timestamps and bare employee IDs
    if _FILENAME_TS.search(value):
        return False
    if re.fullmatch(r"\d{4,6}", value.strip()):
        return False
    if re.search(r"[_/]", value) and re.search(r"\d{4}-\d{2}-\d{2}", value):
        return False
    return bool(_PHONE.search(value))


class SemanticValidator:
    """Cross-checks extracted entities against patterns and confidence."""

    stage_id = "semantic_validation"
    model_id = "semantic-validator-v2"

    def validate_block(self, block: ExtractionBlock) -> list[ValidationResult]:
        results: list[ValidationResult] = []
        text = block.text
        ip_ranges = _ipv4_ranges(text)

        for match in _IPV4.finditer(text):
            results.append(
                ValidationResult(
                    entity_type="ip_address",
                    extracted_value=match.group(0),
                    passed=True,
                    score=min(1.0, block.confidence.value + 0.05),
                )
            )

        for match in _EMAIL.finditer(text):
            if _overlaps((match.start(), match.end()), ip_ranges):
                continue
            results.append(
                ValidationResult(
                    entity_type="email",
                    extracted_value=match.group(0),
                    passed=block.confidence.value >= 0.5,
                    score=block.confidence.value,
                )
            )

        for match in _DATE.finditer(text):
            if _overlaps((match.start(), match.end()), ip_ranges):
                continue
            results.append(
                ValidationResult(
                    entity_type="date",
                    extracted_value=match.group(0),
                    passed=True,
                    score=min(1.0, block.confidence.value + 0.05),
                )
            )

        for match in _URL.finditer(text):
            results.append(
                ValidationResult(
                    entity_type="url",
                    extracted_value=match.group(0),
                    passed=True,
                    score=block.confidence.value,
                )
            )

        for match in _CURRENCY.finditer(text):
            if _overlaps((match.start(), match.end()), ip_ranges):
                continue
            results.append(
                ValidationResult(
                    entity_type="currency",
                    extracted_value=match.group(0),
                    passed=True,
                    score=block.confidence.value,
                )
            )

        for match in _FILENAME_TS.finditer(text):
            results.append(
                ValidationResult(
                    entity_type="filename",
                    extracted_value=match.group(0),
                    passed=True,
                    score=block.confidence.value,
                )
            )

        for match in _PHONE.finditer(text):
            value = match.group(0)
            if _overlaps((match.start(), match.end()), ip_ranges):
                continue
            if not _looks_like_phone(value):
                continue
            results.append(
                ValidationResult(
                    entity_type="phone",
                    extracted_value=value,
                    passed=block.confidence.value >= 0.5,
                    score=block.confidence.value,
                )
            )

        return results

    def process(self, context: PipelineContext) -> StageResult:
        validations: list[ValidationResult] = []
        for block in context.blocks:
            validations.extend(self.validate_block(block))
        for table in context.tables:
            for cell in table.cells:
                if _EMAIL.search(cell.text):
                    validations.append(
                        ValidationResult(
                            entity_type="table_cell",
                            extracted_value=cell.text,
                            passed=cell.confidence.value >= 0.6,
                            score=cell.confidence.value,
                        )
                    )
                elif _looks_like_phone(cell.text):
                    validations.append(
                        ValidationResult(
                            entity_type="table_cell",
                            extracted_value=cell.text,
                            passed=cell.confidence.value >= 0.6,
                            score=cell.confidence.value,
                        )
                    )
        context.validations = validations
        passed = sum(1 for v in validations if v.passed)
        return StageResult(
            success=True,
            message=f"Validated {len(validations)} entities ({passed} passed)",
            metadata={"passed": passed, "total": len(validations)},
        )

    def supported_formats(self) -> list[str]:
        return ["*"]
