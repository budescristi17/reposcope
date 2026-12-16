# RepoScope

[![CI](https://github.com/budescristi17/reposcope/actions/workflows/ci.yml/badge.svg)](https://github.com/budescristi17/reposcope/actions/workflows/ci.yml)

**Discover the hidden architecture of your Git repository.** RepoScope turns local Git history into an offline report of files that change together, maintenance hotspots and contribution patterns.

![RepoScope overview of the synthetic Atlas repository with its co-change network and strongest pairs](examples/overview.png)

Requires Python 3.11+ and Git 2.37+ on your PATH.

```sh
python -m pip install git+https://github.com/budescristi17/reposcope.git
reposcope analyze ../my-project --output report.html
```

Open `report.html` in a browser. No server, account, API key or network connection is needed after installation.

## What changes with a search endpoint?

In the [synthetic example](examples/demo.html), `api/search.py` changed in 40 eligible commits. Of those, **37 also touched `search/index.py`**. That gives a developer reviewing an endpoint change a concrete second file to inspect. The reverse question has a different answer. Only 37 of the index's 44 commits also touched the endpoint.

Open **Change coupling**, search for `api/search.py` and select its node. **Explore impact** shows the directional frequencies and the evidence behind them. Shared work can reflect a feature, a migration or a team convention. Confirm any suspected dependency in the code.

## Installation

Install directly from GitHub with `python -m pip install git+https://github.com/budescristi17/reposcope.git`, or from a clone. Create a virtual environment in the repository root and activate it.

```sh
git clone https://github.com/budescristi17/reposcope.git
cd reposcope
python -m venv .venv
# macOS or Linux
source .venv/bin/activate
# Windows PowerShell
# .\.venv\Scripts\Activate.ps1
python -m pip install .
reposcope --version
```

Jinja2 is the only direct runtime dependency. Git must be installed separately. A modern browser with JavaScript enabled is required to view reports.

## Quick start

```sh
reposcope analyze .
reposcope analyze ../my-project --output history.html --json history.json --anonymize
reposcope analyze ../my-project --since 2025-01-01 --until 2025-12-31 --output year.html
reposcope analyze ../my-project --max-commits 5000 --exclude "fixtures/**" --output recent.html
reposcope analyze ../my-project --min-shared 3 --min-jaccard 0.3 --min-lift 2 --evaluate --output pairs.html
reposcope analyze --help
```

Choose destinations **outside the analyzed working tree and Git metadata**. The default is `report.html` in the current directory. From inside the target it becomes `../<repository>-report.html` relative to the repository root. Parent folders must exist. Use `--force` to replace existing reports. Exit codes are 0 for success, 1 for Git, data or I/O errors, and 2 for invalid arguments.

## Example report

Download [demo.html](examples/demo.html) and open it locally, or inspect [demo.json](examples/demo.json). GitHub's file viewer shows the source. Regenerate both files with the installed package.

```sh
python scripts/generate_demo.py
# Or choose a separate output directory
python scripts/generate_demo.py --out demo-output
```

The seeded generator imports **420 synthetic commits** into a temporary repository named `atlas-synthetic`, then calls the production CLI. The temporary history is discarded. The script replaces `demo.html` and `demo.json` in the destination. Six fictional identities work across 15 months, with a quiet period, a rename, a deletion and three broad maintenance commits. The default analysis finds 91 paths and 75 qualifying relationships in 417 eligible commits.

## Reading the report

- **Overview** shows totals and monthly trends. The graph colors files by top-level directory, sizes them by commit count and weights edges by Jaccard similarity. Drag to pan, use the zoom buttons or Ctrl + scroll, and select nodes by click or Enter. Reset restores the view.
- **Hotspots** combines frequency and churn. Sort the table, search paths or scroll across to inspect both percentile ranks. A busy file may simply be central to current work.
- **Change coupling** shows up to 48 files and 96 edges, halved on narrow displays. Filtering happens before that cap. The table includes every passing pair. Lower the CLI thresholds and regenerate to include weaker evidence.
- **Impact explorer** ranks neighbors by directional confidence, breaking ties by shared count then path. Click column headers to change the sort order.
- **Contributors** shows commit share, file touches, active months and concentration by exact parent directory. One touch is one distinct path in one commit.
- **Evolution** includes a daily calendar, weekday distribution and monthly counts for commits, additions, deletions, churn and active authors. Zero means no retained activity between observed dates. Dates outside that span are unknown.
- **Methodology** records settings, omissions, formulas and interpretation limits. JSON contains the corresponding aggregates, including the complete retained pair list.

## How change coupling works

Each eligible commit is a set of unique retained paths. Consider 100 eligible commits where A changed in 20, B in 15 and both in 10.

| Metric | Calculation | Result |
| --- | --- | ---: |
| Support | 10 / 100 | 10% |
| Confidence A → B | 10 / 20 | 50% |
| Confidence B → A | 10 / 15 | 66.67% |
| Jaccard | 10 / (20 + 15 − 10) | 0.40 |
| Lift | (10 / 100) / ((20 / 100) × (15 / 100)) | 3.33× |

Lift compares actual overlap with the expected overlap under independence. All denominators use the same population, including single-file commits. The defaults require at least **5 shared commits**, **0.20 Jaccard** and **1.5 lift**. Commits with more than 50 retained files contribute to activity but stay out of all coupling counts. Set `--max-files` to change this cutoff.

### Optional chronological evaluation

`--evaluate` trains both coupling and a popularity baseline on the earliest 80% of eligible commits. Equal timestamps at the split stay together on the test side. Only training data determines pair thresholds, frequencies and recommendations. For every seed in every held-out multi-file commit, the other files are the target set. Popularity suggests the five most frequent training paths excluding the seed. Unseen seeds and missing recommendations stay in the evaluation.

Precision@5 is hits divided by five. Recall@5 is hits divided by the number of other files. Both are averaged across seed cases. The synthetic example has 333 training commits, 84 held-out commits and 321 seed cases.

| Method | Precision@5 | Recall@5 |
| --- | ---: | ---: |
| Co-change | 44.55% | 70.52% |
| Popularity | 18.57% | 29.36% |

This demo intentionally includes related files. Measure your own repository before drawing conclusions about recommendation quality.

### Activity and concentration

Churn is lines added plus lines deleted. It measures editing volume. The default hotspot score is `100 × (0.60 × frequency rank + 0.40 × churn rank)`. Each rank is the mean zero-based sorted position among ties divided by the number of files minus one. A singleton gets 0.5. Set `--frequency-weight` between 0 and 1 to allocate the remaining weight to churn.

For each file and directory, one author gets one count per touching commit. The largest share is the dominant contributor share. The Herfindahl–Hirschman Index (HHI) sums the squared shares, giving 1 for one author and 0.5 for two equal shares. Git misses reviews, mentoring, pair work and other context. Commit counts cannot measure knowledge, productivity or quality.

## Scope and exclusions

- RepoScope reads the selected working tree's HEAD and its reachable history. It also supports detached HEAD. Dates use the **committer timestamp in UTC**, inclusive on both ends. `--max-commits` caps matching Git log entries before cleaning.
- Root commits contribute additions. Merge commits are counted separately and excluded from activity and coupling to avoid double counting. Merge-only resolutions are lost. Empty and fully filtered commits are skipped.
- Git detects renames at 50% similarity. The rename counts once at its destination. Earlier history stays under the earlier name. Deletions count at the deleted path. Binary changes count as touches with zero text churn.
- The following directory names are ignored at any depth: `node_modules`, `vendor`, `dist`, `build`, `.venv`, `__pycache__`, `coverage`.
- Excluded basenames and patterns are `*.min.*`, `*.lock`, `package-lock.json`, `npm-shrinkwrap.json`, `pnpm-lock.yaml`, `bun.lockb`, `composer.lock`, `go.sum`, `packages.lock.json`, `project.assets.json`.
- Repeat `--exclude` to add case-sensitive Python `fnmatch` patterns against full repository-relative paths with forward slashes. Here `*` also matches slashes. Quote globs to prevent shell expansion.

## Architecture

```mermaid
flowchart LR
  A[Local HEAD] --> B[Git log -z]
  B --> C[Commit and change records]
  C --> D[Path filters and aggregation]
  D --> E[Hotspots and concentration]
  D --> F[Pair counts and evaluation]
  D --> G[Daily and monthly activity]
  E & F & G --> H[Aggregate data]
  H --> I[JSON]
  H --> J[Standalone HTML with SVG]
```

The CLI and Git reader live in [src/reposcope](src/reposcope). The [analysis package](src/reposcope/analysis) accepts typed commits independently of Git. The [report package](src/reposcope/report) embeds Jinja2-rendered data, CSS and vanilla JavaScript in one document.

## Benchmarks

Run `python scripts/benchmark.py`. The table records a local Windows x64 run with CPython 3.12.10. Times are medians of three runs. Each commit changes 2–7 distinct files within one of 50 modules of ten files each. Input generation, Git extraction, disk I/O and browser layout are outside the timers. Peak memory is incremental Python allocation during a separate analysis run measured with `tracemalloc`. It excludes the prebuilt input and interpreter.

| Commits | Analysis | Peak MiB | Observed pairs | Retained | HTML render | HTML KiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 40.2 ms | 1.82 | 2,221 | 879 | 7.2 ms | 407.8 |
| 5,000 | 185.9 ms | 4.99 | 2,250 | 2,204 | 11.8 ms | 749.2 |
| 10,000 | 367.5 ms | 7.65 | 2,250 | 2,244 | 12.8 ms | 834.6 |

For C commits, F files, P observed pairs and R retained pairs, chronological sorting costs O(C log C). Pair counting visits only observed combinations, O(Σ kᵢ²) for eligible commit sizes kᵢ. Ranking takes O(F log F + R log R). Pair counters use O(P) space. The reader buffers Git output and materializes commits. Monthly statistics also track active file and pair memberships. A broad change still costs Git diff time even when omitted from coupling. Use date limits and commit caps for very large histories. Millions of commits or raising the file threshold substantially can exhaust memory.

## Privacy and limitations

Analysis runs locally using argument arrays. RepoScope disables external diff, text conversion, hooks, signature display and Git transports for the read. It never checks out branches or writes into the analyzed tree. Use an up-to-date Git installation. This tool does not sandbox Git or a machine's local repository configuration.

Git mailmap-normalized emails identify contributors internally. Reports omit identity emails, hashes, messages and source contents. `--anonymize` assigns deterministic labels for the selected population. Labels may shift when the population changes. Paths, branch names, repository names and exclusion patterns remain visible and may contain sensitive text. Review reports before sharing them.

Squashed commits can create artificial links. Shallow histories hide earlier work and can make a boundary commit resemble a large root addition. Rare events, identity aliases and missing history affect estimates. Bare repositories and non-UTF-8 paths are unsupported. When no retained changes remain, the CLI reports an error.

## Development

```sh
python -m pip install -e ".[dev]"
ruff format --check
ruff check
pytest -q --cov=reposcope --cov-report=term-missing
python -m build
```

Optional browser checks use headless Chromium with networking disabled. Install the browser once before running them.

```sh
python -m pip install -e ".[dev,browser]"
python -m playwright install chromium --only-shell
python scripts/generate_demo.py
pytest -q tests/test_browser.py
```

[CI](.github/workflows/ci.yml) checks Python 3.11–3.15, builds the package, tests report generation from the wheel and runs offline browser tests. The optional [Pages workflow](.github/workflows/pages.yml) only runs on manual dispatch. After configuring GitHub Pages to use Actions, it can publish the synthetic HTML alone.

## License

[MIT](LICENSE)
