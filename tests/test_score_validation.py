"""Validation of the flat score-form payload (_parse_score_payload).

Pins the 400 surface that stops an invalid score from being persisted
(range / finite / parse / missing-field / inverted bounds) plus the
all-optional stash path, none of which the happy-path submit tests in
test_submit_score.py exercise.
"""

from __future__ import annotations

from typing import Any

import pytest
from flask.testing import FlaskClient


def _form(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "score_lower": 0.4,
        "score_upper": 0.6,
        "minutes_to_score": 5,
        "explanation": "x",
    }
    base.update(overrides)
    return {k: v for k, v in base.items() if v is not None}


@pytest.mark.parametrize(
    ("body", "error_substr"),
    [
        (_form(score_lower=1.5), "between 0.0 and 1.0"),
        (_form(score_upper=-0.1), "between 0.0 and 1.0"),
        (_form(score_lower="nan"), "must be finite"),
        (_form(score_lower="abc"), "Invalid score_lower value"),
        (_form(score_lower=0.7, score_upper=0.3), "score_lower must not exceed score_upper"),
        (_form(minutes_to_score=-1), "minutes_to_score must be >= 0.0"),
        (_form(score_lower=None), "Missing score_lower"),
        (_form(score_upper=None), "Missing score_upper"),
        (_form(minutes_to_score=None), "Missing minutes_to_score"),
        (_form(explanation=None), "Missing explanation"),
    ],
)
def test_submit_score_rejects_invalid_payload(
    client: FlaskClient, body: dict[str, Any], error_substr: str
) -> None:
    resp = client.post("/api/submit-score", json=body)
    assert resp.status_code == 400
    data = resp.get_json()
    assert data["success"] is False
    assert error_substr in data["error"]


def test_submit_score_accepts_equal_bounds(client: FlaskClient) -> None:
    """A fully-confident scorer can submit lower == upper (e.g. a certain 0)."""
    resp = client.post("/api/submit-score", json=_form(score_lower=0.0, score_upper=0.0))
    assert resp.status_code == 200
    assert resp.get_json()["saved_entry"]["score"]["value"] == 0.0


def test_submit_score_rejects_non_object_body(client: FlaskClient) -> None:
    resp = client.post("/api/submit-score", json=[1, 2, 3])
    assert resp.status_code == 400
    assert resp.get_json()["error"] == "Invalid request"


@pytest.mark.parametrize(
    "body",
    [
        {"score_lower": 0.5},
        {"score_upper": 0.9},
        {"explanation": "work in progress"},
        {"minutes_to_score": 4},
        {},
    ],
)
def test_stash_accepts_partial_payload(client: FlaskClient, body: dict[str, Any]) -> None:
    resp = client.post("/api/stash", json=body)
    assert resp.status_code == 200
    assert resp.get_json()["success"] is True


def test_stash_still_range_checks(client: FlaskClient) -> None:
    # require_complete is False for a stash, but range/parse checks still run,
    # so a stash can't smuggle an out-of-range value past validation.
    resp = client.post("/api/stash", json={"score_lower": 2.0})
    assert resp.status_code == 400
    assert "between 0.0 and 1.0" in resp.get_json()["error"]


def test_stash_still_checks_bound_order(client: FlaskClient) -> None:
    resp = client.post("/api/stash", json={"score_lower": 0.8, "score_upper": 0.2})
    assert resp.status_code == 400
    assert "score_lower must not exceed score_upper" in resp.get_json()["error"]
