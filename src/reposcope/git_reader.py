"""Read a pinned HEAD with one NUL-framed history traversal."""

import os
import re
import subprocess
import warnings
from collections.abc import Iterator
from datetime import UTC, datetime, time
from pathlib import Path

from .models import Change, Commit, Repository, Settings


class HistoryError(Exception):
    pass


def git(path: Path, *args: str) -> bytes:
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(
        GIT_OPTIONAL_LOCKS="0",
        GIT_NO_LAZY_FETCH="1",
        GIT_ALLOW_PROTOCOL="",
        GIT_TERMINAL_PROMPT="0",
        GIT_NO_REPLACE_OBJECTS="1",
        GIT_PAGER="cat",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        LC_ALL="C",
    )
    try:
        result = subprocess.run(
            [
                "git",
                "--no-pager",
                "-C",
                str(path.resolve()),
                "-c",
                "core.fsmonitor=false",
                "-c",
                f"core.hooksPath={os.devnull}",
                "-c",
                "log.showSignature=false",
                "-c",
                "diff.submodule=short",
                "-c",
                "color.ui=false",
                *args,
            ],
            capture_output=True,
            env=env,
            stdin=subprocess.DEVNULL,
        )
    except FileNotFoundError as e:
        raise HistoryError("Git was not found. Install Git and check PATH.") from e
    if result.returncode:
        raise HistoryError(result.stderr.decode(errors="replace").strip() or "Git command failed")
    if result.stderr:
        warnings.warn(result.stderr.decode(errors="replace").strip(), stacklevel=2)
    return result.stdout


def inspect(path: Path) -> Repository:
    if not path.is_dir():
        raise HistoryError(f"Not a directory: {path}")
    root = Path(git(path, "rev-parse", "--show-toplevel").removesuffix(b"\n").decode("utf-8"))
    try:
        head = git(root, "rev-parse", "--verify", "HEAD^{commit}").strip().decode()
    except HistoryError as e:
        raise HistoryError("Empty repository or invalid HEAD. Select a branch with commits.") from e
    branch = git(root, "rev-parse", "--abbrev-ref", "HEAD").decode(errors="replace").rstrip("\n")
    shallow = git(root, "rev-parse", "--is-shallow-repository").strip() == b"true"
    common = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return Repository(
        root,
        branch if branch != "HEAD" else f"detached at {head[:10]}",
        shallow,
        head,
        Path(common.removesuffix(b"\n").decode("utf-8")),
    )


def _path(raw: bytes) -> str:
    if not raw:
        raise ValueError("empty path")
    return raw.decode("utf-8")


_RAW = re.compile(rb":[0-7]{6} [0-7]{6} [a-f0-9]+ [a-f0-9]+ ([ADMTURCXB])\d*")


def parse(raw: bytes) -> Iterator[Commit]:
    """Consume paths by position, even when they resemble record delimiters."""
    fields = iter(raw.split(b"\0"))
    token = next(fields)
    try:
        while token == b"":
            sha = next(fields, None)
            if sha is None:
                return
            if not re.fullmatch(rb"(?:[a-f0-9]{40}|[a-f0-9]{64})", sha):
                raise ValueError("invalid commit header")
            merge = b" " in next(fields)
            stamp = int(next(fields))
            name = next(fields).decode()
            identity = next(fields).decode().casefold() or name
            token = next(fields).removeprefix(b"\n")
            statuses = {}
            while token.startswith(b":"):
                match = _RAW.fullmatch(token)
                if not match:
                    raise ValueError("invalid raw change")
                status = match[1].decode()
                old = _path(next(fields)) if status in "RC" else None
                path = _path(next(fields))
                statuses[path] = (status, old)
                token = next(fields)
            changes = []
            while token:
                plus, minus, path_bytes = token.split(b"\t", 2)
                previous = None
                if not path_bytes:
                    previous = _path(next(fields))
                    path_bytes = next(fields)
                path = _path(path_bytes)
                status, old = statuses.pop(path)
                if previous != old:
                    raise ValueError("inconsistent rename")
                binary = plus == minus == b"-"
                changes.append(
                    Change(
                        path,
                        status,
                        0 if binary else int(plus),
                        0 if binary else int(minus),
                        binary,
                        old,
                    )
                )
                token = next(fields)
            if statuses:
                raise ValueError("missing line statistics")
            yield Commit(sha.decode(), stamp, name, identity, tuple(changes), merge)
        raise ValueError("invalid delimiter")
    except (StopIteration, ValueError, KeyError) as e:
        raise HistoryError(f"Malformed Git log or non-UTF-8 path near record: {e!s}") from e


def history(repo: Repository, settings: Settings) -> Iterator[Commit]:
    args = [
        "log",
        "--root",
        "--raw",
        "--numstat",
        "-z",
        "--find-renames=50%",
        "--no-ext-diff",
        "--no-textconv",
        "--no-show-signature",
        "--no-notes",
        "--no-decorate",
        "--no-color",
        "--no-diff-merges",
        "--ignore-submodules=none",
        "--encoding=UTF-8",
        "--format=%x00%H%x00%P%x00%ct%x00%aN%x00%aE",
    ]
    if settings.since:
        args.append(f"--since-as-filter={settings.since}T00:00:00Z")
    if settings.until:
        end = datetime.combine(settings.until, time.max, UTC)
        args.append(f"--until={end:%Y-%m-%dT%H:%M:%SZ}")
    if settings.max_commits:
        args.append(f"--max-count={settings.max_commits}")
    return parse(git(repo.root, *args, repo.head, "--"))
