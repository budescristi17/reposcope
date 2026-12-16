"""Seeded in-memory benchmark. Generation, Git and disk I/O are outside the timers."""

import gc
import platform
import random
import statistics
import time
import tracemalloc
from pathlib import Path

from reposcope.analysis import analyze
from reposcope.models import Change, Commit, Repository, Settings
from reposcope.report import render


def sample(size: int) -> list[Commit]:
    rng = random.Random(741)
    result = []
    for i in range(size):
        module = rng.randrange(50)
        author = f"Contributor {rng.randrange(20):02}"
        paths = rng.sample(range(10), rng.randint(2, 7))
        changes = tuple(
            Change(f"pkg{module}/f{p}.py", "M", rng.randrange(25), rng.randrange(15)) for p in paths
        )
        result.append(Commit(f"{i:040x}", 1704067200 + i * 3600, author, author, changes))
    return result


def benchmark(size: int) -> None:
    inputs = Repository(Path("benchmark"), "main", False, "synthetic"), sample(size), Settings()
    analysis_ms = []
    rendering_ms = []
    for _ in range(3):
        gc.collect()
        start = time.perf_counter()
        data = analyze(*inputs)
        mid = time.perf_counter()
        report = render(data)
        end = time.perf_counter()
        analysis_ms.append(1000 * (mid - start))
        rendering_ms.append(1000 * (end - mid))
    gc.collect()
    tracemalloc.start()
    analyze(*inputs)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    s = data["summary"]
    print(
        f"{size:6}  {statistics.median(analysis_ms):10.1f}  {peak / 2**20:8.2f}  "
        f"{s['observed_pairs']:8}  {s['pairs']:8}  {statistics.median(rendering_ms):9.1f}  "
        f"{len(report.encode()) / 1024:8.1f}",
        flush=True,
    )


if __name__ == "__main__":
    print(platform.system(), platform.machine(), platform.python_version())
    print("Commits Analysis_ms Peak_MiB  Observed  Retained  Render_ms  HTML_KiB")
    for size in (1000, 5000, 10000):
        benchmark(size)
