"""``sample.json`` -> ``SampleInfo`` loading."""

import json
from pathlib import Path

from scoring.state import DEFAULT_PROJECT_DIR, local_sample_info


def _write_sample(root: Path, uuid: str, data: dict[str, object]) -> None:
    (root / uuid / "project").mkdir(parents=True, exist_ok=True)
    (root / uuid / "sample.json").write_text(json.dumps(data), encoding="utf-8")


def test_fields_read_from_sample_json(tmp_path: Path) -> None:
    _write_sample(
        tmp_path,
        "s1",
        {
            "task": "t",
            "image": "t.tar",
            "task_variant": "v1",
            "project_dir": "/srv/project",
        },
    )
    info = local_sample_info("s1", tmp_path)
    assert info["task_name"] == "t"
    assert info["image"] == "t.tar"
    assert info["task_variant"] == "v1"
    assert info["project_dir"] == "/srv/project"
    assert info["no_metadata"] is False


def test_optional_fields_default(tmp_path: Path) -> None:
    _write_sample(tmp_path, "s2", {"task": "t"})
    info = local_sample_info("s2", tmp_path)
    assert info["image"] == ""
    assert info["task_variant"] == ""
    assert info["project_dir"] == DEFAULT_PROJECT_DIR


def test_missing_sample_json_sets_no_metadata(tmp_path: Path) -> None:
    (tmp_path / "s3" / "project").mkdir(parents=True)
    info = local_sample_info("s3", tmp_path)
    assert info["no_metadata"] is True
    assert info["task_name"] == ""
