from collections import Counter


def percentiles(values: list[int]) -> dict[int, float]:
    """Average of zero-based ranks for ties. A singleton gets the midpoint."""
    ranks = {}
    offset = 0
    for value, n in sorted(Counter(values).items()):
        ranks[value] = (offset + (n - 1) / 2) / (len(values) - 1) if len(values) > 1 else 0.5
        offset += n
    return ranks


def score(files: list[dict], weight: float) -> None:
    frequency = percentiles([f["commits"] for f in files])
    churn = percentiles([f["churn"] for f in files])
    for f in files:
        x, y = frequency[f["commits"]], churn[f["churn"]]
        f.update(frequency_rank=x, churn_rank=y, score=100 * (weight * x + (1 - weight) * y))
    files.sort(key=lambda f: (-f["score"], -f["commits"], f["path"]))
