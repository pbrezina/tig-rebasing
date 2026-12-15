import io
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

from tools.record_demo import NORMALIZED, NORMALIZED_ONLY, ROOT, SUBJECTS, Cast, commit_for, git, prepare


def test_demo_uses_only_disposable_configuration(tmp_path: Path) -> None:
    repo, env = prepare(tmp_path)
    home = tmp_path / "home"
    assert repo == tmp_path / "demo"
    assert env["HOME"] == str(home)
    assert (home / ".config/tig/tig-rebasing").readlink() == ROOT
    assert env["GIT_CONFIG_GLOBAL"] == "/dev/null"
    assert env["GIT_CONFIG_NOSYSTEM"] == "1"
    assert env["SHELL"] == "/bin/sh"
    assert env["ENV"] == env["BASH_ENV"] == "/dev/null"
    assert Path(env["XDG_RUNTIME_DIR"]).is_relative_to(tmp_path)
    assert os.stat(env["XDG_RUNTIME_DIR"]).st_mode & 0o777 == 0o700
    assert git(repo, env, "log", "--format=%s").splitlines() == SUBJECTS
    assert git(repo, env, "log", "-1", "--format=%an <%ae>") == "Demo <demo@example.invalid>"
    assert git(repo, env, "status", "--porcelain") == ""


def test_demo_move_conflicts_can_be_resolved_without_losing_either_change(tmp_path: Path) -> None:
    repo, env = prepare(tmp_path)
    env.update(GIT_SEQUENCE_EDITOR="true", GIT_EDITOR="true")
    git(repo, env, "rebase", "-i", "--autosquash", "--root")
    original_tree = git(repo, env, "rev-parse", "HEAD^{tree}")
    base = commit_for(repo, env, "Add configuration support")
    source = commit_for(repo, env, "Normalize input")
    commits = git(repo, env, "rev-list", "--reverse", f"{base}..demo").splitlines()
    commits.remove(source)
    commits.insert(0, source)
    todo = repo / ".git/demo-todo"
    todo.write_text("".join(f"pick {commit}\n" for commit in commits))
    env["GIT_SEQUENCE_EDITOR"] = shlex.join(
        [sys.executable, "-c", "import shutil,sys; shutil.copyfile(sys.argv[1],sys.argv[2])", str(todo)]
    )
    result = subprocess.run(["git", "rebase", "-i", base], cwd=repo, env=env, capture_output=True, check=False)
    assert result.returncode != 0

    for number, content in enumerate((NORMALIZED_ONLY, NORMALIZED)):
        assert git(repo, env, "ls-files", "-u")
        (repo / "validation.py").write_text(content)
        git(repo, env, "add", "validation.py")
        result = subprocess.run(["git", "rebase", "--continue"], cwd=repo, env=env, capture_output=True, check=False)
        assert (result.returncode == 0) == (number == 1)

    assert (repo / "validation.py").read_text() == NORMALIZED
    assert git(repo, env, "rev-parse", "HEAD^{tree}") == original_tree
    assert git(repo, env, "log", "--format=%s").splitlines() == [
        "Polish documentation",
        "Add search command",
        "Add input validation",
        "Normalize input",
        "Add configuration support",
        "Initial implementation",
    ]
    assert git(repo, env, "status", "--porcelain") == ""
    assert not (repo / ".git/rebase-merge").exists()


def test_cast_records_real_output_and_markers() -> None:
    stream = io.StringIO()
    cast = Cast(stream)
    cast.write("\x1b[2JReal terminal output\r\n")
    cast.event("m", "FIXUP")
    cast.flush()
    header, output, marker = [json.loads(line) for line in stream.getvalue().splitlines()]
    assert (header["version"], header["width"], header["height"]) == (2, 96, 18)
    assert output[1:] == ["o", "\x1b[2JReal terminal output\r\n"]
    assert marker[1:] == ["m", "FIXUP"]
    assert 0 <= output[0] <= marker[0]
