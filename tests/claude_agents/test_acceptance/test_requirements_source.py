import pytest

from claude_agents.acceptance.requirements_source import (
    FileRequirementsSource,
    RequirementsDoc,
)


def test_reads_a_file_into_a_doc(tmp_path) -> None:
    path = tmp_path / "reqs.md"
    path.write_text("AC-1: a user can add a task.", encoding="utf-8")

    doc = FileRequirementsSource(path).fetch()

    assert isinstance(doc, RequirementsDoc)
    assert doc.source_id == "reqs.md"
    assert "add a task" in doc.content


def test_missing_file_raises(tmp_path) -> None:
    with pytest.raises(FileNotFoundError):
        FileRequirementsSource(tmp_path / "nope.md").fetch()


def test_empty_file_raises(tmp_path) -> None:
    path = tmp_path / "blank.md"
    path.write_text("   \n\n", encoding="utf-8")

    with pytest.raises(ValueError):
        FileRequirementsSource(path).fetch()
