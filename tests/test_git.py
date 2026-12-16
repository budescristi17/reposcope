import json
import os
import subprocess
from datetime import date

import pytest

from reposcope.cli import main
from reposcope.git_reader import HistoryError, history, inspect, parse
from reposcope.models import Settings


def git(root, *args, stamp="2025-01-01T00:00:00Z", who="Ada"):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_AUTHOR_NAME=who,
        GIT_COMMITTER_NAME=who,
        GIT_AUTHOR_EMAIL=f"{who}@example.invalid",
        GIT_COMMITTER_EMAIL=f"{who}@example.invalid",
        GIT_AUTHOR_DATE=stamp,
        GIT_COMMITTER_DATE=stamp,
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
    )
    return subprocess.check_output(["git", "-C", str(root), *args], env=env)


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "local repo"
    root.mkdir()
    git(root, "init", "--template=", "-b", "main")
    return root


def commit(repo, files, **kwargs):
    for path, content in files.items():
        dest = repo / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "test", "--allow-empty", **kwargs)


def read(repo, **kw):
    return list(history(inspect(repo), Settings(**kw)))


def test_empty_invalid_and_missing_git(repo, monkeypatch, capsys):
    assert main(["analyze", str(repo)]) == 1
    assert "Empty repository" in capsys.readouterr().err
    assert main(["analyze", str(repo / "absent")]) == 1
    assert main(["analyze", str(repo.parent)]) == 1
    monkeypatch.setenv("PATH", "")

    def missing(*args, **kw):
        raise FileNotFoundError

    monkeypatch.setattr(subprocess, "run", missing)
    with pytest.raises(HistoryError, match="not found"):
        inspect(repo)


def test_root_rename_delete_and_binary(repo):
    old = "util ă± [test].py"
    commit(repo, {old: b"a\nb\n", "image.bin": b"\0\xff"})
    (root,) = read(repo)
    assert root.name == "Ada"
    added = {c.path: c for c in root.changes}
    assert added["image.bin"].binary
    assert added[old].added == 2 and added[old].status == "A"
    git(repo, "mv", old, "file & new.py")
    commit(repo, {})
    (repo / "file & new.py").unlink()
    commit(repo, {})
    commit(repo, {})
    empty, deleted, renamed, _ = read(repo)
    assert empty.changes == ()
    assert deleted.changes[0].deleted == 2 and deleted.changes[0].status == "D"
    assert renamed.changes[0].status == "R" and renamed.changes[0].previous == old
    assert renamed.changes[0].path == "file & new.py"


def test_date_filters_and_limit(repo):
    commit(repo, {"x": b"a\n"}, stamp="2024-12-31T23:59:59Z")
    commit(repo, {"x": b"a\nb\n"})
    commit(repo, {"x": b"c\n"}, stamp="2025-01-02T01:59:59+02:00", who="Bea")
    commit(repo, {"x": b"d\n"}, stamp="2025-01-02T00:00:00Z")
    entries = read(repo, since=date(2025, 1, 1), until=date(2025, 1, 1))
    assert [c.name for c in entries] == ["Bea", "Ada"]
    assert len(read(repo, max_commits=1)) == 1
    assert read(repo, since=date(2026, 1, 1)) == []


def test_branches_merge_shallow_and_detached(repo, tmp_path):
    commit(repo, {"main": b"m"})
    git(repo, "switch", "-c", "feature")
    commit(repo, {"feature": b"f"})
    assert inspect(repo).branch == "feature"
    git(repo, "switch", "main")
    assert len(read(repo)) == 1
    commit(repo, {"second": b"s"})
    git(repo, "merge", "--no-ff", "feature", "-m", "merge")
    entries = read(repo)
    assert len(entries) == 4 and entries[0].merge and not entries[0].changes
    clone = tmp_path / "shallow"
    git(tmp_path, "clone", "--depth=1", repo.as_uri(), str(clone))
    assert inspect(clone).shallow and len(read(clone)) == 1
    git(repo, "switch", "--detach", "HEAD~1")
    assert inspect(repo).branch.startswith("detached at")


def test_mailmap(repo):
    commit(repo, {"a": b"a"})
    commit(repo, {".mailmap": b"One <one@example.invalid> <Ada@example.invalid>\n"})
    assert {c.name for c in read(repo)} == {"One"}


def test_cli_outputs_and_read_only(repo, tmp_path, monkeypatch, capsys):
    commit(repo, {"a.py": b"test\n", "data/sub/foo": b"removed", "build/cache": b"ignore"})
    (repo / "a.py").write_bytes(b"uncommitted")
    before = {p: p.read_bytes() for p in repo.rglob("*") if p.is_file()}
    monkeypatch.chdir(repo)
    args = ["analyze", ".", "--json", "../out.json", "--exclude", "data/**", "--anonymize"]
    assert main(args) == 0
    assert "Commits analyzed" in capsys.readouterr().out
    data = json.loads((tmp_path / "out.json").read_text(encoding="utf-8"))
    assert data["summary"]["files"] == 1 and data["summary"]["added"] == 1
    assert data["exclusions"]["paths"] == 2
    html = tmp_path / "local repo-report.html"
    raw = html.read_bytes()
    assert b"Contributor 01" in raw and b"Ada" not in raw and b"@example.invalid" not in raw
    with pytest.raises(SystemExit):
        main(args)
    assert main([*args, "--force"]) == 0 and html.read_bytes() == raw
    assert before == {p: p.read_bytes() for p in repo.rglob("*") if p.is_file()}
    assert main(["analyze", ".", "--force", "--exclude", "*"]) == 1


@pytest.mark.parametrize(
    "args",
    [
        ["--max-commits", "0"],
        ["--frequency-weight", "1.1"],
        ["--min-lift", "-0.1"],
        ["--min-lift", "nan"],
        ["--since", "bad"],
        ["--since", "2026-01-01", "--until", "2024-01-01"],
        ["--json", "a", "--output", "a"],
        ["--output", "./.git/config", "--force"],
        ["--output", "../missing/sub.html"],
    ],
)
def test_bad_flags(repo, monkeypatch, args):
    commit(repo, {"x": b"x"})
    monkeypatch.chdir(repo)
    with pytest.raises(SystemExit) as exc:
        main(["analyze", ".", *args])
    assert exc.value.code == 2


def test_machine_framing():
    path = b":leading\tspaces\n</script>"
    header = b"\0" + b"1" * 40 + b"\0\0" + b"100\0name\0email\0\n"
    change = b":000000 100644 0000000 abc1234 A\0" + path + b"\0" + b"2\t0\t" + path + b"\0"
    (c,) = parse(header + change)
    assert c.changes[0].path == path.decode()
    for bad in (
        b"oops",
        header + change[:-1],
        header + change.replace(path, b"\xff"),
        header + b":bad\0",
        b"\0bad\0",
    ):
        with pytest.raises(HistoryError):
            list(parse(bad))


def test_subdirectory_and_git_configuration(repo):
    commit(repo, {"src/a": b"aaa", "docs/b": b"bbb"})
    git(repo, "config", "diff.external", "missing-diff")
    git(repo, "config", "color.ui", "always")
    git(repo, "config", "log.showSignature", "true")
    assert {c.path for c in read(repo / "src")[0].changes} == {"src/a", "docs/b"}


def test_shallow_report(repo, tmp_path, capsys):
    commit(repo, {"a": b"a"})
    commit(repo, {"a": b"b"})
    clone = tmp_path / "limited"
    git(tmp_path, "clone", "--depth=1", repo.as_uri(), str(clone))
    destination = tmp_path / "shallow.html"
    assert main(["analyze", str(clone), "--output", str(destination), "--max-commits", "1"]) == 0
    assert "shallow clone" in capsys.readouterr().err
    assert "Shallow clone" in destination.read_text(encoding="utf-8")
