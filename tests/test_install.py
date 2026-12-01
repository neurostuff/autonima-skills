"""install.sh run the one-line way: piped into bash, with no clone of the package yet."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")


def package_repo(tmp_path) -> Path:
    """A git repository holding the package as it is on disk, for install.sh to clone."""
    repo = tmp_path / "pkg"
    repo.mkdir()
    for part in ("skills", "agents"):
        shutil.copytree(ROOT / part, repo / part, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("install.sh", "pyproject.toml", "uv.lock", "requirements.lock.txt"):
        shutil.copy2(ROOT / name, repo / name)
    git = ["git", "-C", str(repo), "-c", "user.email=t@example.org", "-c", "user.name=t"]
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-qm", "package"], check=True)
    return repo


def piped_install(repo: Path, workspace: Path, cwd: Path) -> subprocess.CompletedProcess:
    """`curl -fsSL .../install.sh | bash -s -- WORKSPACE`, with the script on stdin."""
    return subprocess.run(["bash", "-s", "--", str(workspace), "--no-env"], cwd=cwd,
                          input=(ROOT / "install.sh").read_text(), capture_output=True, text=True,
                          env={"PATH": "/usr/bin:/bin", "HOME": str(cwd),
                               "AUTONIMA_SKILLS_REPO": f"file://{repo}"})


def test_a_piped_install_fetches_the_package_into_a_new_workspace(tmp_path):
    repo, ws = package_repo(tmp_path), tmp_path / "my reviews"
    out = piped_install(repo, ws, tmp_path)
    assert out.returncode == 0, out.stderr
    assert (ws / "autonima-skills" / "skills" / "cbma-review" / "SKILL.md").exists()
    link = ws / ".claude" / "skills" / "cbma-review"
    assert link.is_symlink() and link.resolve() == (ws / "autonima-skills" / "skills" / "cbma-review").resolve()
    assert (ws / ".claude" / "agents" / "cbma-stage-runner.md").exists()
    assert (ws / ".autonima-skills.lock").exists()
    assert "fetched the package" in out.stdout and "Installed. Next:" in out.stdout
    assert "cbma-review skill" in out.stdout


def test_a_second_piped_install_reuses_the_clone(tmp_path):
    repo, ws = package_repo(tmp_path), tmp_path / "ws"
    assert piped_install(repo, ws, tmp_path).returncode == 0
    marker = ws / "autonima-skills" / "LOCAL_EDIT"
    marker.write_text("kept")
    out = piped_install(repo, ws, tmp_path)
    assert out.returncode == 0, out.stderr
    assert "using the existing package" in out.stdout and marker.exists()


def test_install_from_a_clone_needs_no_network_or_git(tmp_path):
    out = subprocess.run(["bash", str(ROOT / "install.sh"), str(tmp_path / "new" / "ws"), "--no-env"],
                         capture_output=True, text=True,
                         env={"PATH": "/usr/bin:/bin", "AUTONIMA_SKILLS_REPO": "file:///nonexistent"})
    assert out.returncode == 0, out.stderr
    assert not (tmp_path / "new" / "ws" / "autonima-skills").exists()
    assert (tmp_path / "new" / "ws" / ".claude" / "skills" / "cbma-review").is_symlink()
