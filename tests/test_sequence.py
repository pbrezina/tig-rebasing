from pathlib import Path

from tig_rebasing.cli import main


def test_sequence_editor_needs_no_session(tmp_path: Path) -> None:
    source = tmp_path / "planned todo"
    destination = tmp_path / "Git todo"
    source.write_bytes(b"pick 1234\n")
    assert main(["sequence", str(source), str(destination)]) == 0
    assert destination.read_bytes() == source.read_bytes()
