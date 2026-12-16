import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from reposcope.analysis import analyze, excluded
from reposcope.analysis.coupling import count_pairs, evaluate
from reposcope.analysis.hotspots import percentiles
from reposcope.models import Change, Commit, Repository, Settings
from reposcope.report import render

REPO = Repository(Path("project"), "main", False, "sha")
LOOSE = Settings(min_shared=1, min_jaccard=0, min_lift=0)


def test_reference_population():
    baskets = [("A", "B")] * 10 + [("A",)] * 10 + [("B",)] * 5 + [("C",)] * 75
    counts, observed, rows = count_pairs(baskets, Settings())
    assert len(baskets) == 100
    assert counts == {"A": 20, "B": 15, "C": 75}
    assert observed == len(rows) == 1
    r = rows[0]
    assert r["shared"] == 10
    assert r["support"] == 0.10
    assert r["ab"] == 0.50
    assert r["ba"] == pytest.approx(0.6666667)
    assert r["jaccard"] == 0.40
    assert r["lift"] == pytest.approx(3.3333333)
    for stricter in [Settings(min_shared=11), Settings(min_lift=4), Settings(min_jaccard=0.41)]:
        assert count_pairs(baskets, stricter)[2] == []


def event(i, paths, author="A", merge=False):
    return Commit(
        str(i),
        int(datetime(2025, i, 1, tzinfo=UTC).timestamp()),
        author,
        author.lower() + "@example.invalid",
        tuple(Change(p, "M", i, 1) for p in paths),
        merge,
    )


def test_population_and_deduplication():
    data = analyze(
        REPO,
        [
            event(1, ["x", "y", "x", "vendor/i"]),
            event(2, ["x"]),
            event(3, ["x", "y", "z"]),
            event(4, ["x", "y"], merge=True),
            event(5, []),
            event(6, ["vendor/j"]),
        ],
        Settings(min_shared=1, min_lift=0, max_files=2),
    )
    assert data["summary"]["eligible"] == 2
    assert data["summary"]["commits"] == 3
    assert data["exclusions"] == dict(paths=2, changes=2, large=1, merges=1, empty=1, filtered=1)
    assert data["pairs"] == [
        dict(
            a="x",
            b="y",
            shared=1,
            count_a=2,
            count_b=1,
            support=0.5,
            jaccard=0.5,
            ab=0.5,
            ba=1,
            lift=1,
        )
    ]
    assert data["monthly"][0] == dict(month="2025-01", files=2, pairs=1)


def test_churn_hhi_and_activity():
    commits = [event(2, ["a/x", "a/y"], "B"), event(1, ["a/x"])]
    d = analyze(REPO, commits, Settings())
    x, y = d["files"]
    assert x["first"] == "2025-01-01" and x["last"] == "2025-02-01"
    assert x["months"] == x["contributors"] == 2
    assert x["hhi"] == x["dominant"] == 0.5
    assert y["hhi"] == 1
    assert d["directories"] == [dict(path="a", commits=2, contributors=2, hhi=0.5, dominant=0.5)]
    assert x["churn"] == 5 and x["added"] == 3 and x["deleted"] == 2
    assert d["summary"]["churn"] == 8 and d["summary"]["single"] == 1
    assert [x["score"], y["score"]] == [100, 0]
    assert d["people"][0]["touch_share"] == pytest.approx(1 / 3)
    assert d["people"][1]["share"] == 0.5
    assert d == analyze(REPO, reversed(commits), Settings())


def test_weights_and_ties():
    assert percentiles([]) == {}
    assert percentiles([3, 3, 7]) == {3: 0.25, 7: 1.0}
    assert percentiles([1]) == {1: 0.5}
    changes = [event(1, ["a"]), event(2, ["a"]), event(7, ["b"])]
    assert analyze(REPO, changes, Settings(frequency_weight=0.8))["files"][0]["path"] == "a"
    assert analyze(REPO, changes, Settings(frequency_weight=0.1))["files"][0]["path"] == "b"


def test_empty_and_insufficient_populations():
    assert count_pairs([], LOOSE) == ({}, 0, [])
    assert count_pairs([("A", "B")], Settings())[2] == []
    for commits in [[], [event(2, [])], [event(1, ["a", "b"])]]:
        d = analyze(REPO, commits, Settings(max_files=1, evaluate=True))
        assert not d["pairs"] and d["evaluation"] is None
        assert d["summary"]["eligible"] == 0


def test_holdout_includes_unseen_and_never_uses_future():
    events = [(i, ("a", "b")) for i in range(8)] + [(8, ("a", "b")), (9, ("c", "d"))]
    r = evaluate(events, LOOSE)
    assert r["train"] == 8 and r["test"] == 2 and r["seeds"] == 4
    assert r["coupling"] == r["popular"] == dict(precision=0.1, recall=0.5)
    assert evaluate([(0, ("a", "b"))] * 10, LOOSE) is None
    assert evaluate(events[:8] + [(8, ("a",)), (9, ("b",))], LOOSE) is None
    assert evaluate(events[:7] + [(8, ("a", "b"))] + events[8:], LOOSE)["train"] == 7


@pytest.mark.parametrize(
    "path",
    [
        "a/node_modules/x",
        "vendor/a",
        "dist/b",
        "a/build/x",
        ".venv/v",
        "__pycache__/x",
        "coverage/y",
        "a.min.js",
        "yarn.lock",
        "package-lock.json",
        "pnpm-lock.yaml",
        "a/tmp/cache",
    ],
)
def test_filters(path):
    assert excluded(path, ("a/tmp/**",))
    assert not excluded("builder/foo", ())


def test_safe_render_and_masking():
    path = "</script><script>window.bad=true</script>"
    repo = Repository(Path("test & repo"), "<img onerror=alert(1)>", False, "sha")
    commits = [event(1, [path], "A <script>"), event(2, [path], "untrusted@example.invalid")]
    data = analyze(repo, commits, Settings())
    html = render(data)
    assert "<img onerror" not in html and path not in html
    assert "\\u003c/script" in html and "test &amp; repo" in html
    assert "@example.invalid" not in html
    assert "innerHTML" not in html and "script src=" not in html
    assert html == render(data)
    masked = analyze(repo, commits, Settings(anonymize=True))
    assert "A <script>" not in json.dumps(masked)
    assert [p["name"] for p in masked["people"]] == ["Contributor 01", "Contributor 02"]


def test_name_collisions_and_large_commit():
    first = Commit("a", 1, "Jamie", "one", tuple(Change(str(i)) for i in range(51)))
    other = Commit("b", 2, "Jamie", "two", (Change("1"),))
    d = analyze(REPO, [first, other], Settings())
    assert d["summary"]["eligible"] == 1
    assert d["exclusions"]["large"] == 1
    assert d["summary"]["files"] == 51
    assert [a["name"] for a in d["people"]] == ["Jamie", "Jamie (2)"]
    assert d["summary"]["single"] == 50
