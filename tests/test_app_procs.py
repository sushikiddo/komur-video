"""
tests/test_app_procs.py - app/procs.py için birim testleri (TDD Adım 1 - RED aşaması).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace
import pytest

# Proje kökünü sys.path'e ekle
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import app.procs as procs


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_dir, check=True, capture_output=True)

    init_file = repo_dir / "README.md"
    init_file.write_text("# Test Repo\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=repo_dir, check=True, capture_output=True)

    draft_dir = repo_dir / "app" / "draft"
    draft_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(procs, "ROOT", repo_dir)
    monkeypatch.setattr(procs, "DRAFT", draft_dir)

    return repo_dir


@pytest.mark.skipif(os.name != "nt", reason="PowerShell runner yalnız Windows'ta")
def test_run_gemini_uses_runner_and_returns_exit(tmp_path: Path, repo: Path) -> None:
    fake_ps1 = tmp_path / "fake_runner.ps1"
    fake_ps1.write_text('Write-Output "fake output"\nexit 3\n', encoding="utf-8")

    code, output = procs.run_gemini(
        short_prompt="test prompt",
        model="gemini-4-hydrogen-medium",
        timeout=30,
        runner=fake_ps1,
    )
    assert code == 3
    assert "fake output" in output


def test_revert_outside_draft_keeps_preexisting_changes(repo: Path) -> None:
    a_file = repo / "a.txt"
    b_file = repo / "b.txt"
    a_file.write_text("a committed\n", encoding="utf-8")
    b_file.write_text("b committed\n", encoding="utf-8")

    subprocess.run(["git", "add", "a.txt", "b.txt"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "add a and b"], cwd=repo, check=True, capture_output=True)

    # a.txt önceden değiştirilmiş
    a_file.write_text("a modified before\n", encoding="utf-8")

    before = procs.git_snapshot()
    assert any("a.txt" in line for line in before)

    # Çalıştırma sırasında b.txt değişir, c.txt eklenir, draft dosyası eklenir
    b_file.write_text("b modified during run\n", encoding="utf-8")
    c_file = repo / "c.txt"
    c_file.write_text("c new\n", encoding="utf-8")
    draft_scenes = repo / "app" / "draft" / "scenes.json"
    draft_scenes.write_text('{"title": "draft"}\n', encoding="utf-8")

    reverted = procs.revert_outside_draft(before)

    assert reverted == ["b.txt", "c.txt"]
    assert a_file.read_text(encoding="utf-8") == "a modified before\n"
    assert b_file.read_text(encoding="utf-8") == "b committed\n"
    assert not c_file.exists()
    assert draft_scenes.exists()


def test_restore_secrets_moves_stash_back(tmp_path: Path, repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(procs, "os", SimpleNamespace(name="nt", environ=os.environ, path=os.path))
    localappdata = tmp_path / "localappdata"
    monkeypatch.setenv("LOCALAPPDATA", str(localappdata))

    stash_id = "test-stash-123"
    stash_dir = localappdata / "gemini-delegate" / "hidden" / stash_id
    files_dir = stash_dir / "files"
    files_dir.mkdir(parents=True, exist_ok=True)

    manifest_file = stash_dir / "manifest.json"
    manifest_data = {
        "dir": str(repo),
        "files": [".env"],
    }
    manifest_file.write_text(json.dumps(manifest_data), encoding="utf-8")

    stashed_env = files_dir / ".env"
    stashed_env.write_text("SECRET=123\n", encoding="utf-8")

    env_in_repo = repo / ".env"
    assert not env_in_repo.exists()

    result = procs.restore_secrets()

    assert result is True
    assert env_in_repo.exists()
    assert env_in_repo.read_text(encoding="utf-8") == "SECRET=123\n"
    assert not stash_dir.exists()


def test_restore_secrets_false_when_no_env(tmp_path: Path, repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(procs, "os", SimpleNamespace(name="nt", environ=os.environ, path=os.path))
    localappdata = tmp_path / "localappdata"
    monkeypatch.setenv("LOCALAPPDATA", str(localappdata))

    env_in_repo = repo / ".env"
    if env_in_repo.exists():
        env_in_repo.unlink()

    result = procs.restore_secrets()
    assert result is False


def test_commit_video_commits_only_three_paths(repo: Path) -> None:
    (repo / "scenes.json").write_text('{"title": "Başlık"}\n', encoding="utf-8")
    (repo / "index.html").write_text("<html></html>\n", encoding="utf-8")
    assets_dir = repo / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    (assets_dir / "voice.m4a").write_bytes(b"dummy audio data")

    other_file = repo / "other.txt"
    other_file.write_text("uncommitted file\n", encoding="utf-8")

    commit_hash = procs.commit_video(6, "Başlık")
    assert isinstance(commit_hash, str) and len(commit_hash.strip()) > 0

    msg = subprocess.run(
        ["git", "log", "-1", "--format=%s"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout.strip()
    assert msg == "Video 06: Başlık"

    diff_tree = subprocess.run(
        ["git", "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout.splitlines()
    committed_files = {f.replace("\\", "/") for f in diff_tree}
    assert committed_files == {"scenes.json", "index.html", "assets/voice.m4a"}

    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout
    assert "other.txt" in status


def test_run_check_parses_output(repo: Path) -> None:
    shutil.copy2(PROJECT_ROOT / "check_scenes.py", repo / "check_scenes.py")

    draft_scenes = repo / "app" / "draft" / "scenes.json"
    draft_scenes.write_text('{"scenes": []}\n', encoding="utf-8")

    res = procs.run_check(draft_scenes)

    assert isinstance(res, dict)
    assert set(res.keys()) >= {"ok", "errors", "warnings", "text"}
    assert isinstance(res["ok"], bool)
    assert isinstance(res["errors"], list)
    assert isinstance(res["warnings"], list)
    assert isinstance(res["text"], str)


def test_revert_outside_draft_handles_turkish_filenames(repo: Path) -> None:
    before = procs.git_snapshot()
    new_file = repo / "sözlük.txt"
    new_file.write_text("gemini yazdı\n", encoding="utf-8")
    reverted = procs.revert_outside_draft(before)
    assert reverted == ["sözlük.txt"]
    assert not new_file.exists()


def test_git_snapshot_uses_no_optional_locks(repo: Path, monkeypatch) -> None:
    import subprocess as sp
    seen = []
    real = sp.run

    def spy(cmd, *a, **k):
        seen.append(cmd)
        return real(cmd, *a, **k)

    monkeypatch.setattr(procs.subprocess, "run", spy)
    procs.git_snapshot()
    assert "--no-optional-locks" in seen[0]


def test_restore_dirty_puts_back_preexisting_modified_file(repo: Path) -> None:
    import subprocess as sp
    f = repo / "a.txt"
    f.write_text("commit edilmiş\n", encoding="utf-8")
    sp.run(["git", "add", "a.txt"], cwd=repo, check=True, capture_output=True)
    sp.run(["git", "commit", "-m", "a"], cwd=repo, check=True, capture_output=True)
    f.write_text("kullanıcının değişikliği\n", encoding="utf-8")
    backup = procs.backup_dirty()
    f.write_text("gemini bozdu\n", encoding="utf-8")
    assert procs.restore_dirty(backup) == ["a.txt"]
    assert f.read_text(encoding="utf-8") == "kullanıcının değişikliği\n"
    assert procs.restore_dirty(procs.backup_dirty()) == []


@pytest.mark.skipif(os.name != "nt", reason="PowerShell runner yalnız Windows'ta")
def test_gemini_busy_follows_runner_lock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert procs.gemini_busy() is False  # kilit dosyası yok
    lock = tmp_path / "gemini-delegate" / "run.lock"
    lock.parent.mkdir(parents=True)
    lock.write_text("", encoding="utf-8")
    assert procs.gemini_busy() is False  # dosya var ama kimse tutmuyor
    # Runner'ın yaptığı gibi paylaşımsız aç
    holder = subprocess.Popen(
        ["powershell", "-NoProfile", "-Command",
         f"$f=[IO.File]::Open('{lock}','OpenOrCreate','ReadWrite','None'); 'held'; Start-Sleep 20"],
        stdout=subprocess.PIPE, text=True,
    )
    try:
        assert holder.stdout.readline().strip() == "held"
        assert procs.gemini_busy() is True
    finally:
        holder.kill()
        holder.wait()
    assert procs.gemini_busy() is False


def test_run_check_passes_banned_and_require(repo: Path, monkeypatch) -> None:
    seen = []

    class R:
        returncode = 0
        stdout = "0 hata, 0 uyarı"
        stderr = ""

    monkeypatch.setattr(procs.subprocess, "run", lambda cmd, **k: seen.append(cmd) or R())
    procs.run_check(repo / "x.json", banned=["neon", "uzay"], require_world=True)
    assert seen[0][-3:] == ["--banned", "neon,uzay", "--require-world"]


def test_video_commits_reads_world_at_each_video_commit(repo: Path) -> None:
    (repo / "scenes.json").write_text('{"world": "neon"}', encoding="utf-8")
    subprocess.run(["git", "add", "scenes.json"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "Video 06: Başlık"], cwd=repo, check=True, capture_output=True)
    got = procs.video_commits()
    assert got[0][0] == "Video 06: Başlık" and '"neon"' in got[0][1]


def test_video_commits_limit_counts_distinct_videos(repo: Path) -> None:
    for i, nn in enumerate([1, 2, 2, 2]):
        (repo / "scenes.json").write_text(f'{{"world": "w{i}"}}', encoding="utf-8")
        subprocess.run(["git", "add", "scenes.json"], cwd=repo, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-m", f"Video {nn:02d}: t"], cwd=repo, check=True, capture_output=True)
    got = procs.video_commits(limit=2)
    assert [s for s, _ in got][-1] == "Video 01: t"


posix_only = pytest.mark.skipif(os.name == "nt", reason="Mac/Linux runner")


@pytest.fixture
def gemini_state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    state_home = tmp_path / "xdg-state"
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setenv("XDG_STATE_HOME", str(state_home))
    return state_home / "gemini-delegate"


def _make_stash(state: Path, name: str, root: Path, files: dict[str, str]) -> Path:
    stash = state / "hidden" / name
    for rel, content in files.items():
        path = stash / "files" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    (stash / "manifest.json").write_text(
        json.dumps({"dir": str(root.resolve()), "files": list(files)}), encoding="utf-8"
    )
    return stash


@posix_only
def test_restore_secrets_posix_restores_only_this_project(gemini_state: Path, repo: Path) -> None:
    stash = _make_stash(gemini_state, "ours", repo, {".env": "test env", ".build/eleven.key": "test key"})
    other = repo.parent / "other-project"
    other_stash = _make_stash(gemini_state, "other", other, {".env": "other env"})

    assert procs.restore_secrets() is True
    assert (repo / ".env").read_text(encoding="utf-8") == "test env"
    assert (repo / ".build/eleven.key").read_text(encoding="utf-8") == "test key"
    assert not stash.exists()
    assert (other_stash / "files/.env").is_file()
    assert not (other / ".env").exists()


@posix_only
@pytest.mark.parametrize("dangling_link", [False, True])
def test_restore_secrets_posix_keeps_conflicting_stash(
    gemini_state: Path, repo: Path, dangling_link: bool
) -> None:
    stash = _make_stash(gemini_state, "ours", repo, {".env": "old env", ".build/eleven.key": "test key"})
    env = repo / ".env"
    if dangling_link:
        env.symlink_to("missing")
    else:
        env.write_text("current env", encoding="utf-8")

    assert procs.restore_secrets() is (not dangling_link)
    if dangling_link:
        assert env.readlink() == Path("missing")
    else:
        assert env.read_text(encoding="utf-8") == "current env"
    assert (stash / "files/.env").read_text(encoding="utf-8") == "old env"
    assert (stash / "manifest.json").is_file()
    assert (repo / ".build/eleven.key").read_text(encoding="utf-8") == "test key"
    assert not (stash / "files/.build/eleven.key").exists()


def _fake_py_runner(path: Path, exit_code: int = 0) -> Path:
    path.write_text(
        "import json, sys\n"
        "print('fake py output')\n"
        "print(json.dumps(sys.argv[1:]))\n"
        f"sys.exit({exit_code})\n",
        encoding="utf-8",
    )
    return path


def test_run_gemini_runs_py_runner_by_extension(tmp_path: Path, repo: Path) -> None:
    runner = _fake_py_runner(tmp_path / "fake_runner.py", exit_code=3)
    code, output = procs.run_gemini("test prompt", model="m", timeout=30, runner=runner)
    assert code == 3
    assert "fake py output" in output


@posix_only
def test_run_gemini_posix_default_uses_env_runner_with_args(
    tmp_path: Path, repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner = _fake_py_runner(tmp_path / "gemini-run.py")
    monkeypatch.setenv("KOMUR_GEMINI_RUNNER", str(runner))
    code, output = procs.run_gemini("merhaba dünya", model="gemini-x", timeout=45)
    assert code == 0
    args = json.loads(output.strip().splitlines()[-1])
    assert args == [
        "--dir", str(repo), "--edit", "--hide-secrets",
        "--model", "gemini-x", "--timeout-sec", "45",
        "--prompt", "merhaba dünya",
    ]


@posix_only
def test_posix_lock_blocks_recovery_until_process_dies(gemini_state: Path, repo: Path) -> None:
    assert procs.gemini_busy() is False  # kilit dosyası yok
    stash = _make_stash(gemini_state, "ours", repo, {".env": "test env"})
    lock = gemini_state / "run.lock"
    lock.write_text("", encoding="utf-8")
    assert procs.gemini_busy() is False  # dosya var ama kimse tutmuyor
    holder = subprocess.Popen(
        [sys.executable, "-c",
         "import fcntl, sys, time\n"
         f"f = open({str(lock)!r}, 'w')\n"
         "fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)\n"
         "print('held', flush=True)\n"
         "time.sleep(20)\n"],
        stdout=subprocess.PIPE, text=True,
    )
    try:
        assert holder.stdout.readline().strip() == "held"
        assert procs.gemini_busy() is True
        assert procs.restore_secrets() is False
        assert (stash / "files/.env").is_file()
        assert not (repo / ".env").exists()
    finally:
        holder.kill()
        holder.wait()
    assert procs.gemini_busy() is False
    assert procs.restore_secrets() is True
    assert (repo / ".env").read_text(encoding="utf-8") == "test env"
    assert not stash.exists()


def test_run_gemini_default_runner_ships_with_project(
    tmp_path: Path, repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fikir bul hatası: runner kullanıcı klasöründeki bir skill'deydi, skill silinince Gemini durdu."""
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(tmp_path / "bos-home"))
    monkeypatch.delenv("KOMUR_GEMINI_RUNNER", raising=False)
    seen: list[list[str]] = []

    class Done:
        returncode, stdout, stderr = 0, "", ""

    monkeypatch.setattr(procs.subprocess, "run", lambda cmd, **k: seen.append(cmd) or Done())
    assert procs.run_gemini("p", model="m", timeout=30) == (0, "")
    runner = Path(next(a for a in seen[0] if a.endswith((".ps1", ".py"))))
    assert runner.is_file() and runner.is_relative_to(PROJECT_ROOT / "tools")
