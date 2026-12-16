from collections import Counter, defaultdict
from collections.abc import Sequence
from itertools import combinations

from ..models import Settings

Basket = tuple[str, ...]


def count_pairs(baskets: Sequence[Basket], settings: Settings) -> tuple[Counter, int, list[dict]]:
    counts: Counter[str] = Counter()
    pairs: Counter[tuple[str, str]] = Counter()
    for paths in baskets:
        counts.update(paths)
        pairs.update(combinations(paths, 2))

    total = len(baskets)
    rows = []
    for (a, b), shared in pairs.items():
        if shared < settings.min_shared:
            continue
        x, y = counts[a], counts[b]
        jaccard = shared / (x + y - shared)
        lift = shared * total / (x * y)
        if jaccard >= settings.min_jaccard and lift >= settings.min_lift:
            rows.append(
                dict(
                    a=a,
                    b=b,
                    count_a=x,
                    count_b=y,
                    shared=shared,
                    support=shared / total,
                    ab=shared / x,
                    ba=shared / y,
                    jaccard=jaccard,
                    lift=lift,
                )
            )
    rows.sort(key=lambda r: (-r["jaccard"], -r["shared"], r["a"], r["b"]))
    return counts, len(pairs), rows


def evaluate(events: list[tuple[int, Basket]], settings: Settings) -> dict | None:
    """Macro-average over every seed in held-out multi-file commits, including unseen seeds."""
    split = len(events) * 4 // 5
    while split and events[split - 1][0] == events[split][0]:
        split -= 1
    if not split:
        return None
    counts, _, rows = count_pairs([paths for _, paths in events[:split]], settings)
    neighbors = defaultdict(list)
    for row in rows:
        for a, b, key in (("a", "b", "ab"), ("b", "a", "ba")):
            neighbors[row[a]].append((-row[key], -row["shared"], row[b]))
    popular = sorted(counts, key=lambda p: (-counts[p], p))[:6]
    top = {p: [v[2] for v in sorted(items)[:5]] for p, items in neighbors.items()}
    metrics = {"coupling": [0.0, 0.0], "popular": [0.0, 0.0]}
    n = 0
    for _, paths in events[split:]:
        if len(paths) < 2:
            continue
        actual = set(paths)
        for seed in paths:
            n += 1
            base = [p for p in popular if p != seed][:5]
            for key, choices in (("coupling", top.get(seed, [])), ("popular", base)):
                hits = len(actual.intersection(choices))
                metrics[key][0] += hits / 5
                metrics[key][1] += hits / (len(paths) - 1)
    if not n:
        return None
    return dict(
        train=split,
        test=len(events) - split,
        seeds=n,
        **{k: dict(precision=p / n, recall=r / n) for k, (p, r) in metrics.items()},
    )
