from dataclasses import dataclass
from datetime import date
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Change:
    path: str
    status: str = "M"
    added: int = 0
    deleted: int = 0
    binary: bool = False
    previous: str | None = None


@dataclass(frozen=True, slots=True)
class Commit:
    sha: str
    timestamp: int
    name: str
    identity: str
    changes: tuple[Change, ...]
    merge: bool = False


@dataclass(frozen=True)
class Repository:
    root: Path
    branch: str
    shallow: bool
    head: str
    common_dir: Path | None = None


@dataclass(frozen=True)
class Settings:
    since: date | None = None
    until: date | None = None
    max_commits: int | None = None
    exclude: tuple[str, ...] = ()
    anonymize: bool = False
    min_shared: int = 5
    min_jaccard: float = 0.20
    min_lift: float = 1.5
    max_files: int = 50
    frequency_weight: float = 0.60
    evaluate: bool = False
