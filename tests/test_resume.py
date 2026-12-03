from pathlib import Path

from tig_rebasing.commands.resume import stage_all
from tig_rebasing.git import output


def test_add_all_includes_untracked_files_and_deletions(repo: Path) -> None:
    (repo / "new-file").write_text("new\n")
    (repo / "D").unlink()
    stage_all(repo)
    status = output("status", "--porcelain")
    assert "A  new-file" in status
    assert "D  D" in status
