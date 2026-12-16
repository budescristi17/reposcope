"""Build synthetic history only in a fresh temporary Git directory."""

import argparse
import os
import random
import subprocess
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from reposcope.cli import main

PEOPLE = ("Ari Vale", "Noa Lin", "Mika Hart", "Sam Reed", "Eli Moss", "Ren Silva")
MODULES = (
    (
        "auth/service.py",
        "api/login.py",
        "tests/test_login.py",
        "auth/tokens.py",
        "db/users.py",
        "auth/policy.py",
    ),
    (
        "orders/cart.py",
        "api/checkout.py",
        "tests/test_cart.py",
        "orders/pricing.py",
        "db/products.py",
        "orders/discounts.py",
    ),
    (
        "billing/invoice.py",
        "billing/tax.py",
        "tests/test_tax.py",
        "api/payments.py",
        "db/payments.py",
    ),
    ("search/index.py", "api/search.py", "tests/test_search.py", "search/rank.py", "db/query.py"),
    ("config/settings.py", "config/defaults.toml", "docs/deploy.md", "tests/test_config.py"),
    ("docs/api.md", "docs/quickstart.md", "README.md", "docs/setup.md"),
    ("db/session.py", "db/schema.sql", "tests/test_db.py", "db/migrate.py"),
)


def make_history() -> bytes:
    rng = random.Random(741)
    stream = bytearray()
    contents = defaultdict(bytes)
    base = datetime(2024, 10, 1, tzinfo=UTC)
    working_days = [d for d in range(456) if not 148 <= d < 174 and (d + 1) % 7 < 5]
    dates = sorted(
        base
        + timedelta(
            days=rng.choice(working_days),
            seconds=rng.randrange(28800, 69000),
        )
        for _ in range(420)
    )
    for i, day in enumerate(dates):
        group = rng.choices(range(len(MODULES)), weights=[25, 20, 16, 12, 8, 9, 10])[0]
        paths = MODULES[group]
        who = group % 6 if rng.random() < 0.54 else rng.randrange(6)
        chosen = [
            p
            for p, prob in zip(paths, (0.92, 0.81, 0.65, 0.48, 0.41, 0.32), strict=False)
            if rng.random() < prob
        ]
        if not chosen:
            chosen = [rng.choice(paths)]
        if rng.random() < 0.24:
            chosen.append(
                rng.choice(
                    (
                        "config/settings.py",
                        "db/session.py",
                        "docs/api.md",
                        "api/login.py",
                        "orders/cart.py",
                    )
                )
            )
        bridge = (
            "config/settings.py",
            "db/users.py",
            "orders/pricing.py",
            "db/session.py",
            "docs/setup.md",
            "docs/deploy.md",
            "auth/tokens.py",
        )[group]
        if i % 5 < 2:
            chosen.append(bridge)
        if i % 16 == 0:
            chosen.extend(["build/cache.txt", "package-lock.json"])
        if i in (0, 199, 380):
            chosen.extend(f"migrations/v{n:03}.sql" for n in range(55))
        if i == 0:
            chosen.extend(["auth/legacy.py", "docs/intro.md"])
        if i < 175:
            chosen = ["docs/intro.md" if p == "docs/quickstart.md" else p for p in chosen]
        person = PEOPLE[who]
        stamp = int(day.timestamp())
        msg = f"Update {paths[0].split('/')[0]} behavior ({i + 1})"
        stream.extend(
            f"commit refs/heads/main\ncommitter {person} <dev{who}@example.invalid> {stamp} +0000\ndata {len(msg)}\n{msg}\n".encode()
        )
        if i == 175:
            stream.extend(b"R docs/intro.md docs/quickstart.md\n")
            contents["docs/quickstart.md"] = contents.pop("docs/intro.md")
        if i == 302:
            stream.extend(b"D auth/legacy.py\n")
        for path in dict.fromkeys(chosen):
            existing = contents[path].splitlines(keepends=True)
            for _ in range(min(len(existing), rng.randrange(5))):
                existing.pop(rng.randrange(len(existing)))
            content = b"".join(existing) + b"".join(
                f"# {path} revision {i} line {j}\n".encode() for j in range(rng.randint(1, 12))
            )
            contents[path] = content
            stream.extend(
                f"M 100644 inline {path}\ndata {len(content)}\n".encode() + content + b"\n"
            )
        stream.extend(b"\n")
    return bytes(stream) + b"done\n"


def generate(destination: Path) -> int:
    destination.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "atlas-synthetic"
        subprocess.run(
            ["git", "init", "-q", "--template=", "-b", "main", str(root)], env=env, check=True
        )
        subprocess.run(
            ["git", "-C", str(root), "fast-import", "--quiet"],
            env=env,
            input=make_history(),
            check=True,
        )
        return main(
            [
                "analyze",
                str(root),
                "--evaluate",
                "--force",
                "--output",
                str(destination / "demo.html"),
                "--json",
                str(destination / "demo.json"),
            ]
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("examples"))
    raise SystemExit(generate(parser.parse_args().out))
