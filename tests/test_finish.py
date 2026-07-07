"""Assert /api/finish marks the sample "done scoring".

There is no Hawk in this fork: ``/api/finish`` stamps ``finished_at`` on the
sample's record in ``history.jsonl`` (via :func:`scoring.store.set_finished`)
and the resulting derived status is ``done`` so navigation stops landing on the
sample. An optional ``{"free_form_text": "..."}`` body carries the scorer's
closing thoughts, kept as ``finish_note`` and emitted by the export.
"""

from __future__ import annotations

from pathlib import Path

from flask.testing import FlaskClient

from scoring.store import (
    STATUS_DONE,
    derive_queue_status,
    has_finish_event,
    load_score_file,
    score_log_lines,
)
from tests.conftest import SAMPLE_UUID, SCORER_EMAIL


def test_finish_returns_success(client: FlaskClient) -> None:
    resp = client.post("/api/finish")
    assert resp.status_code == 200
    assert resp.get_json()["success"] is True


def test_finish_records_finished_at(client: FlaskClient, samples_dir: Path) -> None:
    resp = client.post("/api/finish")
    assert resp.status_code == 200

    score_file = load_score_file(samples_dir, SAMPLE_UUID)
    assert score_file is not None
    assert has_finish_event(score_file) is True
    assert isinstance(score_file.get("finished_at"), str)


def test_finish_marks_sample_done(client: FlaskClient, samples_dir: Path) -> None:
    resp = client.post("/api/finish")
    assert resp.status_code == 200

    # The sample's derived status reads done once a finish event is recorded.
    score_file = load_score_file(samples_dir, SAMPLE_UUID)
    assert derive_queue_status(score_file, skipped=False) == STATUS_DONE


def test_finish_carries_free_form_text(client: FlaskClient, samples_dir: Path) -> None:
    text = "Rubric could use an example between 0.4 and 0.6."
    resp = client.post("/api/finish", json={"free_form_text": text})
    assert resp.status_code == 200

    score_file = load_score_file(samples_dir, SAMPLE_UUID)
    assert score_file is not None
    note = score_file["finish_note"]
    assert note == {"text": text, "author": SCORER_EMAIL}

    # The note surfaces in the export as a finish info event.
    lines = score_log_lines(score_file)
    finish_lines = [ln for ln in lines if ln.get("info_data", {}).get("event") == "finish"]
    assert len(finish_lines) == 1
    prov = finish_lines[0]["info_data"]["provenance"]
    assert prov["author"] == SCORER_EMAIL
    assert prov["reason"] == "finish"
    assert prov["metadata"]["free_form_text"] == text
    assert isinstance(prov["metadata"]["scoring_version"], str)


def test_finish_without_text_writes_no_note(client: FlaskClient, samples_dir: Path) -> None:
    resp = client.post("/api/finish", json={})
    assert resp.status_code == 200

    score_file = load_score_file(samples_dir, SAMPLE_UUID)
    assert score_file is not None
    assert "finish_note" not in score_file
    # No note -> no finish line in the export.
    assert score_log_lines(score_file) == []


def test_finish_rejects_malformed_body(client: FlaskClient, samples_dir: Path) -> None:
    """A present-but-unparseable body 400s instead of silently dropping the note."""
    resp = client.post("/api/finish", data="{not json", content_type="application/json")
    assert resp.status_code == 400
    assert load_score_file(samples_dir, SAMPLE_UUID) is None


def test_reopen_clears_finish_note(client: FlaskClient, samples_dir: Path) -> None:
    client.post("/api/finish", json={"free_form_text": "thoughts"})
    resp = client.post("/api/reopen")
    assert resp.status_code == 200

    score_file = load_score_file(samples_dir, SAMPLE_UUID)
    assert not has_finish_event(score_file)
    assert score_file is None or "finish_note" not in score_file
