import os
from pathlib import Path

import pytest

from src.repository_tools import RepositoryTools, ToolInputError
from src.tool_dispatcher import ToolExecutionError


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src/app.py").write_text("first\nneedle here\nlast\n", encoding="utf-8")
    return RepositoryTools(tmp_path)


def test_read_search_inspect_and_no_mutation(repo):
    path = repo.root / "src/app.py"
    before = path.read_bytes()
    assert repo.dispatch("read_file", {"path": "src/app.py", "start_line": 2, "max_lines": 1}) == {
        "path": "src/app.py", "content": "2: needle here", "truncated": True}
    assert repo.dispatch("search_text", {"query": "needle"})["matches"] == [
        {"path": "src/app.py", "line": 2, "text": "needle here"}]
    assert repo.dispatch("inspect_file", {"path": "src/app.py"})["size"] == len(before)
    assert repo.dispatch("inspect_file", {"path": "missing"})["exists"] is False
    assert path.read_bytes() == before


@pytest.mark.parametrize("path", ["../outside", "/etc/passwd", "src/../../x", "src\\x", "", "a\x00b", ".env", ".env.local", ".git/config", ".ssh/id_rsa", "key.pem", ".venv-python39-backup/key", "credentials.json"])
def test_blocked_paths(repo, path):
    with pytest.raises(ToolInputError):
        repo.dispatch("read_file", {"path": path})


@pytest.mark.parametrize("name,args", [
    ("exec", {}), ("read_file", {}), ("read_file", {"path": "x", "execute": True}),
    ("read_file", {"path": "src/app.py", "max_lines": True}),
    ("read_file", {"path": "src/app.py", "start_line": 0}),
    ("list_files", {"limit": 201}), ("search_text", {"query": ""}),
    ("search_text", {"query": ".", "max_results": -1}),
])
def test_invalid_arguments(repo, name, args):
    with pytest.raises(ToolInputError):
        repo.dispatch(name, args)


def test_symlinks_and_exclusions(repo, tmp_path):
    outside = tmp_path.parent / (tmp_path.name + "-outside")
    outside.write_text("private", encoding="utf-8")
    (repo.root / "link").symlink_to(outside)
    (repo.root / "linked_dir").symlink_to(repo.root / "src", target_is_directory=True)
    (repo.root / ".env").write_text("secret")
    assert repo.dispatch("list_files", {})["files"] == ["src/app.py"]
    for path in ("link", "linked_dir/app.py"):
        with pytest.raises(ToolExecutionError):
            repo.dispatch("read_file", {"path": path})


def test_directory_swap_during_open_is_rejected(repo, monkeypatch):
    original = os.open
    swapped = False
    def race(path, flags, *args, **kwargs):
        nonlocal swapped
        if path == "src" and not swapped:
            swapped = True
            (repo.root / "src").rename(repo.root / "saved")
            (repo.root / "src").symlink_to(repo.root / "saved", target_is_directory=True)
        return original(path, flags, *args, **kwargs)
    monkeypatch.setattr(os, "open", race)
    with pytest.raises(ToolExecutionError):
        repo.dispatch("read_file", {"path": "src/app.py"})


def test_special_and_oversized_files(repo):
    os.mkfifo(repo.root / "pipe")
    with pytest.raises(ToolInputError):
        repo.dispatch("read_file", {"path": "pipe"})
    for name, data in [("large", b"a" * (repo.max_file_bytes + 1)), ("binary", b"a\x00b"), ("bad_utf8", b"\xff")]:
        (repo.root / name).write_bytes(data)
        with pytest.raises(ToolInputError):
            repo.dispatch("read_file", {"path": name})


def test_secret_redaction_and_multiline_key(repo):
    (repo.root / "sample.txt").write_text("api_key = 'do-not-send'\n-----BEGIN PRIVATE KEY-----\nhidden\n-----END PRIVATE KEY-----\nnormal\n")
    content = repo.dispatch("read_file", {"path": "sample.txt"})["content"]
    assert "do-not-send" not in content and "hidden" not in content
    assert "[REDACTED" in content and "normal" in content
    assert "5: normal" in content
    assert repo.dispatch("search_text", {"query": "do-not-send"})["matches"] == []


def test_scan_and_result_budgets(repo):
    (repo.root / "second.txt").write_text("needle\n" * 10)
    assert repo.dispatch("list_files", {"limit": 1})["truncated"] is True
    assert len(repo.dispatch("search_text", {"query": "needle", "max_results": 1})["matches"]) == 1
    repo.max_scan_entries = 1
    assert repo.dispatch("list_files", {})["truncated"] is True


def test_search_skips_binary_and_limits_bytes(repo):
    (repo.root / "binary").write_bytes(b"\x00")
    result = repo.dispatch("search_text", {"query": "missing"})
    assert result["skipped_files"] == 1
    repo.max_search_bytes = 1
    assert repo.dispatch("search_text", {"query": "needle"})["truncated"] is True


def test_instances_do_not_share_root(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(); b.mkdir()
    (a / "x").write_text("alpha")
    (b / "x").write_text("beta")
    assert "alpha" in RepositoryTools(a).dispatch("read_file", {"path": "x"})["content"]
    assert "beta" in RepositoryTools(b).dispatch("read_file", {"path": "x"})["content"]
