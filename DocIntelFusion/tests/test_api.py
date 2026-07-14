"""API and feature verification tests."""

from __future__ import annotations

from docintel_fusion.api.feature_matrix import BLUEPRINT_FEATURES, build_feature_verification

try:
    from fastapi.testclient import TestClient
    from docintel_fusion.api.app import create_app
    _HAS_HTTPX = True
except RuntimeError:
    _HAS_HTTPX = False


def test_blueprint_has_16_features() -> None:
    assert len(BLUEPRINT_FEATURES) == 16


def test_feature_verification_without_context() -> None:
    rows = build_feature_verification()
    assert len(rows) == 16
    statuses = {r["status"] for r in rows}
    assert "planned" in statuses
    assert "interface" in statuses


def test_api_health_and_features() -> None:
    if not _HAS_HTTPX:
        return
    client = TestClient(create_app())
    assert client.get("/health").json()["status"] == "ok"
    features = client.get("/api/features").json()["features"]
    assert len(features) == 16
    assert client.get("/").status_code == 200
