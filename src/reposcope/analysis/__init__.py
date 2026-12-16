"""Aggregate committed file changes. Identity keys never leave this module."""

from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from fnmatch import fnmatchcase
from itertools import combinations
from pathlib import PurePosixPath

from ..models import Commit, Repository, Settings
from .coupling import count_pairs, evaluate
from .hotspots import score

DIRECTORIES = ("node_modules", "vendor", "dist", "build", ".venv", "__pycache__", "coverage")
FILENAMES = (
    "*.min.*",
    "*.lock",
    "package-lock.json",
    "npm-shrinkwrap.json",
    "pnpm-lock.yaml",
    "bun.lockb",
    "composer.lock",
    "go.sum",
    "packages.lock.json",
    "project.assets.json",
)


def excluded(path: str, patterns: tuple[str, ...]) -> bool:
    *parents, name = path.split("/")
    return (
        any(d in DIRECTORIES for d in parents)
        or any(fnmatchcase(name, p) for p in FILENAMES)
        or any(fnmatchcase(path, p) for p in patterns)
    )


@dataclass
class Activity:
    authors: Counter[str] = field(default_factory=Counter)
    months: set[str] = field(default_factory=set)
    added: int = 0
    deleted: int = 0
    binary: int = 0
    first: str = ""
    last: str = ""

    def describe(self) -> dict:
        n = self.authors.total()
        return dict(
            commits=n,
            contributors=len(self.authors),
            months=len(self.months),
            added=self.added,
            deleted=self.deleted,
            churn=self.added + self.deleted,
            binary=self.binary,
            first=self.first,
            last=self.last,
            dominant=max(self.authors.values()) / n,
            hhi=sum((v / n) ** 2 for v in self.authors.values()),
        )


def distribution(
    names: dict[str, str],
    authors: Counter[str],
    touches: Counter[str],
    active: dict[str, set[str]],
    anonymize: bool,
) -> tuple[dict[str, str], list[dict]]:
    labels = {}
    used = set()
    for i, uid in enumerate(sorted(names), 1):
        name = names[uid]
        if anonymize or not name.strip() or "@" in name:
            name = f"Contributor {i:02}"
        label = name
        while label in used:
            label += f" ({i})"
        used.add(label)
        labels[uid] = label
    n = authors.total()
    total_touches = touches.total()
    people = [
        dict(
            name=labels[u],
            commits=authors[u],
            months=len(active[u]),
            share=authors[u] / n,
            touches=touches[u],
            touch_share=touches[u] / total_touches,
        )
        for u in sorted(authors, key=labels.get)
    ]
    return labels, people


def monthly_activity(
    events: list[tuple[int, tuple[str, ...]]], pairs: list[dict], by_file: dict[str, Activity]
) -> list[dict]:
    retained = {(p["a"], p["b"]) for p in pairs}
    active_pairs = defaultdict(set)
    for timestamp, paths in events:
        month = datetime.fromtimestamp(timestamp, UTC).date().isoformat()[:7]
        active_pairs[month].update(pair for pair in combinations(paths, 2) if pair in retained)
    monthly_files = Counter(m for stats in by_file.values() for m in stats.months)
    return [
        dict(month=m, files=n, pairs=len(active_pairs[m])) for m, n in sorted(monthly_files.items())
    ]


def analyze(
    repo: Repository,
    commits: Iterable[Commit],
    settings: Settings,
    progress: Callable[[str], None] | None = None,
) -> dict:
    by_file = defaultdict(Activity)
    by_dir = defaultdict(Counter)
    authors = Counter()
    touches = Counter()
    active = defaultdict(set)
    names = {}
    days = defaultdict(Counter)
    participants = defaultdict(set)
    events = []
    statuses = Counter()
    skipped = set()
    read = merges = empty = filtered = large = removed = 0
    if progress:
        progress("Processing file changes")
    for commit in sorted(commits, key=lambda c: (c.timestamp, c.sha)):
        read += 1
        if commit.merge:
            merges += 1
            continue
        if not commit.changes:
            empty += 1
            continue
        day = datetime.fromtimestamp(commit.timestamp, UTC).date().isoformat()
        month = day[:7]
        uid = commit.identity
        paths = set()
        directories = set()
        for change in commit.changes:
            path = change.path
            if excluded(path, settings.exclude):
                removed += 1
                skipped.add(path)
                continue
            paths.add(path)
            directories.add(str(PurePosixPath(path).parent))
            stats = by_file[path]
            stats.added += change.added
            stats.deleted += change.deleted
            stats.binary += int(change.binary)
            stats.first = stats.first or day
            stats.last = day
            stats.months.add(month)
            statuses[change.status] += 1
            days[day]["added"] += change.added
            days[day]["deleted"] += change.deleted
        if not paths:
            filtered += 1
            continue
        for path in paths:
            by_file[path].authors[uid] += 1
        for directory in directories:
            by_dir[directory][uid] += 1
        names[uid] = commit.name
        authors[uid] += 1
        touches[uid] += len(paths)
        active[uid].add(month)
        days[day]["commits"] += 1
        participants[day].add(uid)
        if len(paths) > settings.max_files:
            large += 1
        else:
            events.append((commit.timestamp, tuple(sorted(paths))))

    if progress:
        progress("Calculating change coupling")
    counts, observed, pairs = count_pairs([paths for _, paths in events], settings)
    monthly = monthly_activity(events, pairs, by_file)
    files = [dict(path=p, eligible=counts[p], **stats.describe()) for p, stats in by_file.items()]
    score(files, settings.frequency_weight)
    if progress:
        progress("Analyzing contribution distribution")
    labels, people = distribution(names, authors, touches, active, settings.anonymize)
    n = authors.total()
    directories = [
        dict(
            path=p,
            commits=c.total(),
            contributors=len(c),
            dominant=max(c.values()) / c.total(),
            hhi=sum((v / c.total()) ** 2 for v in c.values()),
        )
        for p, c in by_dir.items()
    ]
    directories.sort(key=lambda d: (-d["commits"], d["path"]))
    daily = [
        dict(day=day, authors=sorted(labels[u] for u in participants[day]), **values)
        for day, values in days.items()
    ]
    config = asdict(settings)
    config.update(
        since=str(settings.since) if settings.since else None,
        until=str(settings.until) if settings.until else None,
        directories=DIRECTORIES,
        filenames=FILENAMES,
    )
    added = sum(f["added"] for f in files)
    deleted = sum(f["deleted"] for f in files)
    return dict(
        schema=1,
        repository=repo.root.name,
        branch=repo.branch,
        shallow=repo.shallow,
        settings=config,
        summary=dict(
            read=read,
            commits=n,
            contributors=len(people),
            files=len(files),
            added=added,
            deleted=deleted,
            churn=added + deleted,
            binary=sum(f["binary"] for f in files),
            single=sum(f["contributors"] == 1 for f in files),
            statuses=dict(statuses),
            eligible=len(events),
            observed_pairs=observed,
            pairs=len(pairs),
            first=daily[0]["day"] if daily else None,
            last=daily[-1]["day"] if daily else None,
        ),
        exclusions=dict(
            merges=merges,
            empty=empty,
            filtered=filtered,
            paths=len(skipped),
            changes=removed,
            large=large,
        ),
        monthly=monthly,
        files=files,
        pairs=pairs,
        people=people,
        directories=directories,
        daily=daily,
        evaluation=evaluate(events, settings) if settings.evaluate else None,
    )
