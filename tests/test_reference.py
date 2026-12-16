"""Check the optimized counters against direct set intersections on a small history."""

import random
from itertools import combinations
from pathlib import Path

import pytest

from reposcope.analysis import analyze
from reposcope.models import Change, Commit, Repository, Settings


def test_independent_calculations():
    rng = random.Random(301)
    names = [f"src/{i}.py" for i in range(10)]
    commits = []
    for i in range(120):
        changes = tuple(
            Change(p, "M", rng.randrange(15), rng.randrange(5))
            for p in rng.sample(names, rng.randint(1, 8))
        )
        author = rng.choice("ABCD")
        commits.append(Commit(str(i), 1704067200 + i * 86400, author, author, changes))
    d = analyze(
        Repository(Path("ref"), "main", False, "sha"),
        commits,
        Settings(min_shared=1, min_lift=0, min_jaccard=0, max_files=5),
    )
    eligible = [c for c in commits if len(c.changes) <= 5]
    ids = {p: {c.sha for c in eligible if p in [x.path for x in c.changes]} for p in names}
    rows = {(p["a"], p["b"]): p for p in d["pairs"]}
    for a, b in combinations(names, 2):
        overlap = ids[a] & ids[b]
        if not overlap:
            assert (a, b) not in rows
            continue
        row = rows[a, b]
        assert row["shared"] == len(overlap)
        assert row["ab"] == len(overlap) / len(ids[a])
        assert row["ba"] == len(overlap) / len(ids[b])
        assert row["jaccard"] == len(overlap) / len(ids[a] | ids[b])
        assert row["support"] == len(overlap) / len(eligible)
        independent = len(ids[a]) / len(eligible) * len(ids[b]) / len(eligible)
        assert row["lift"] == pytest.approx(row["support"] / independent)

    for f in d["files"]:
        edits = [(c.name, x) for c in commits for x in c.changes if x.path == f["path"]]
        assert f["commits"] == len(edits)
        assert f["churn"] == sum(x.added + x.deleted for _, x in edits)
        shares = [sum(n == name for n, _ in edits) / len(edits) for name in "ABCD"]
        assert f["hhi"] == pytest.approx(sum(p * p for p in shares))
        assert f["dominant"] == max(shares)
        for key, rank in [("commits", "frequency_rank"), ("churn", "churn_rank")]:
            ordered = sorted(x[key] for x in d["files"])
            places = [i for i, v in enumerate(ordered) if v == f[key]]
            assert f[rank] == pytest.approx(sum(places) / len(places) / (len(names) - 1))
        assert f["score"] == pytest.approx(60 * f["frequency_rank"] + 40 * f["churn_rank"])
    assert sum(x["commits"] for x in d["daily"]) == len(commits)
    assert sum(x["share"] for x in d["people"]) == pytest.approx(1)
    assert d["directories"][0]["commits"] == len(commits)
