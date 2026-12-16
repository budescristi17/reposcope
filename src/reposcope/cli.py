import argparse
import json
import math
import sys
import time
from dataclasses import fields
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import __version__
from .analysis import analyze
from .git_reader import HistoryError, history, inspect
from .models import Settings
from .report import render


def positive(value: str) -> int:
    x = int(value)
    if x < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return x


def nonnegative(value: str) -> float:
    x = float(value)
    if not math.isfinite(x) or x < 0:
        raise argparse.ArgumentTypeError("expected a finite non-negative value")
    return x


def fraction(value: str) -> float:
    x = nonnegative(value)
    if x > 1:
        raise argparse.ArgumentTypeError("expected a number between 0 and 1")
    return x


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(
        prog="reposcope", description="Discover the hidden architecture of your Git repository."
    )
    cli.add_argument("--version", action="version", version=f"RepoScope {__version__}")
    sub = cli.add_subparsers(required=True)
    p = sub.add_parser(
        "analyze",
        help="Explore local HEAD history and write an offline report",
        description="Read committed history from HEAD. Save reports outside the analyzed working tree.",
    )
    p.add_argument("path", type=Path, help="Git working tree")
    p.add_argument(
        "-o",
        "--output",
        type=Path,
        help="HTML outside the tree (default: report.html in current directory or next to the repository)",
    )
    p.add_argument("--json", type=Path, help="also save aggregate JSON outside the tree")
    p.add_argument("--force", action="store_true", help="replace existing report files")
    for option in ("since", "until"):
        p.add_argument(
            "--" + option, type=date.fromisoformat, metavar="YYYY-MM-DD", help="inclusive UTC date"
        )
    p.add_argument("--max-commits", type=positive, help="cap matching log entries before cleaning")
    p.add_argument(
        "--exclude", action="append", default=[], help="exclude a repo-relative glob (repeatable)"
    )
    p.add_argument(
        "--min-shared",
        type=positive,
        default=5,
        help="minimum shared commits (default %(default)s)",
    )
    p.add_argument(
        "--min-jaccard",
        type=fraction,
        default=0.20,
        help="minimum Jaccard similarity (default %(default)s)",
    )
    p.add_argument(
        "--min-lift", type=nonnegative, default=1.5, help="minimum lift (default %(default)s)"
    )
    p.add_argument(
        "--max-files",
        type=positive,
        default=50,
        help="maximum files per coupling commit (default %(default)s)",
    )
    p.add_argument(
        "--frequency-weight",
        type=fraction,
        default=0.60,
        help="frequency weight (remaining weight goes to churn) (default %(default)s)",
    )
    p.add_argument("--anonymize", action="store_true", help="replace contributor names with labels")
    p.add_argument(
        "--evaluate", action="store_true", help="measure chronological recommendation performance"
    )
    return cli


def save(path: Path, text: str, force: bool) -> None:
    if not force:
        with path.open("x", encoding="utf8", newline="\n") as f:
            f.write(text)
        return
    # Stage replacements on the destination volume to preserve an old report on write failure.
    staged = NamedTemporaryFile("w", encoding="utf8", newline="\n", dir=path.parent, delete=False)
    temp = Path(staged.name)
    try:
        with staged:
            staged.write(text)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def progress(message: str) -> None:
    print(message + "...", flush=True)


def main(argv: list[str] | None = None) -> int:
    cli = parser()
    args = cli.parse_args(argv)
    if args.since and args.until and args.since > args.until:
        cli.error("--since must be on or before --until")
    args.exclude = tuple(args.exclude)
    settings = Settings(**{f.name: getattr(args, f.name) for f in fields(Settings)})
    start = time.perf_counter()
    try:
        repo = inspect(args.path)
        default = Path.cwd() / "report.html"
        if default.resolve().is_relative_to(repo.root.resolve()):
            default = repo.root.parent / f"{repo.root.name}-report.html"
        output = args.output or default
        if args.json and args.json.resolve() == output.resolve():
            cli.error("HTML and JSON destinations must differ")
        for path in [output] + ([args.json] if args.json else []):
            protected = (repo.root, repo.common_dir)
            if path.is_symlink() or any(
                path.resolve().is_relative_to(p.resolve()) for p in protected if p
            ):
                cli.error(
                    f"Choose an output outside the working tree and Git metadata, without symlinks: {path}"
                )
            if not path.parent.is_dir() or path.is_dir():
                cli.error(f"Invalid output location: {path}")
            if path.exists() and not args.force:
                cli.error(f"{path} exists. Choose a new path or use --force.")
        print(
            f"RepoScope {__version__}\nRepository   {repo.root.name!r}\nBranch       {repo.branch!r}"
        )
        if repo.shallow:
            print("Warning: shallow clone, history is incomplete.", file=sys.stderr)
        progress("Reading Git history")
        data = analyze(repo, history(repo, settings), settings, progress)
        s = data["summary"]
        if not s["commits"]:
            raise HistoryError(
                f"No file changes after filtering {s['read']} log entries. Check dates and exclusions."
            )
        progress("Generating report")
        save(output, render(data), args.force)
        if args.json:
            save(
                args.json,
                json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                args.force,
            )
        for label, key in [
            ("Commits analyzed", "commits"),
            ("Contributors", "contributors"),
            ("Files analyzed", "files"),
            ("Eligible commits", "eligible"),
            ("Coupled file pairs", "pairs"),
        ]:
            print(f"{label:22} {s[key]:>8,}")
        print(
            f"Skipped {s['read'] - s['commits']} commits and {data['exclusions']['paths']} unique paths."
        )
        print(f"Completed in {time.perf_counter() - start:.2f}s\nReport saved to {output}")
        if args.json:
            print(f"JSON saved to {args.json}")
        return 0
    except (OSError, HistoryError, UnicodeError, OverflowError) as e:
        print(f"reposcope: {e}", file=sys.stderr)
        return 1
