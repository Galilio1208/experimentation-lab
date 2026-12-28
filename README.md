# Should longer headlines become the default?

[Interactive case study](https://galilio1208.github.io/Galilio1208/cases/experiments.html) · [Watch the walkthrough](https://galilio1208.github.io/Galilio1208/cases/experiments.html#film) · [Implementation and trial protocol](IMPLEMENTATION.md) · [Saurabh Malik](https://github.com/Galilio1208)

**Hold the launch.** Across 2,055 randomized headline tests in the archive’s holdout, choosing the longest option over the shortest with the same image gained **6.30 clicks per 10,000 impressions**. The 95% interval runs from +3.56 to +9.05. A publisher needing five extra clicks to cover costs would still risk a loss.

[![Expected gains and week-clustered intervals in the holdout, traffic sensitivity and exploration sample](results/comparison.svg)](dashboard.html)

[Download the interactive dashboard](dashboard.html?raw=true) and open it locally. Try **£500 review**, inspect the tests with large wording changes, or export the decision and underlying evidence as CSV. Everything runs offline.

## Where the decision changes

Suppose 10 million future impressions are available, each extra click contributes £0.20 and the proposed review process costs £1,000 more. Five extra clicks per 10,000 would cover that bill. These are planning assumptions. The archive contains no revenue data.

| Extra review cost | Clicks needed per 10,000 | Expected net | Net at the interval bounds | Decision |
|---|---:|---:|---:|---|
| £1,000 | 5.0 | +£261 | −£287 to +£809 | Hold |
| £500 | 2.5 | +£761 | +£213 to +£1,309 | Eligible for a pilot |

The rule requires the lower confidence bound to clear the hurdle. At £0.20 per extra click, the lower bound covers about **£713**. A pilot still needs to protect qualified reading and complaints. [Compare nine cost and value scenarios](results/economics.csv).

## What the tests establish

- **The comparison holds the image fixed.** Within each randomized test, [SQL](sql/pairs.sql) finds the image with the largest spread in headline lengths. It selects the longest and shortest options before consulting outcomes. Other changes in wording travel with length. Simply adding words may produce an entirely different result.
- **The denominator matters.** The selected holdout pairs account for 14,930,459 impressions. Averaging rates equally across tests gives 1.165% for shorter headlines and 1.228% for longer ones. Weighting both sides by paired traffic gives +6.04 extra clicks per 10,000. The separate exploratory partition gives +6.70. [Review the estimates](results/effects.csv).
- **Averages hide variation.** Longer options won 1,139 of 2,055 individual comparisons. Gains averaged +11.76 where headlines differed by at least 30 characters and +3.57 for smaller differences. Editors chose the variants. The gap itself was never randomized. These exploratory slices cannot justify a 30-character rule.
- **The archive has a known assignment issue.** We excluded every test touching the [flagged dates](https://upworthy.natematias.com/2024-06-upworthy-archive-update.html) and ran a sample ratio mismatch screen on all original arms. Restoring the five otherwise eligible holdout tests flagged by that screen changes +6.30 to +6.27. [Audit exclusions](results/screening.csv) or [inspect paired counts](results/pairs.csv).

## Reproduce locally

Use Python 3.12. SQLite comes with Python. After installing the packages the complete analysis works without a network connection.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python analysis.py
python dashboard.py
python -m unittest -v
```

The [workflow](.github/workflows/analysis.yml) regenerates all published results and checks for changes. The [implementation guide](IMPLEMENTATION.md) explains uncertainty, the fixed-horizon follow-up test, browser checks and acceptance criteria. [pilot.py](pilot.py) processes a future two-arm readout. No new trial has been run.

## Source and scope

J. Nathan Matias, Kevin Munger, Marianne Aubin Le Quéré and Charles Ebersole (2021). [The Upworthy Research Archive, a time series of 32,487 experiments in U.S. media](https://doi.org/10.1038/s41597-021-00934-7). *Scientific Data*. The exploratory and holdout files from [OSF](https://osf.io/jd64p/) are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Source notes](data/README.md) document attribution, transformations and the optional raw-file rebuild.

This independent portfolio study uses historical aggregates from 2013–2015. It cannot identify unique readers, verify actual attention, recover every assignment rule or measure article quality. Both archive partitions cover similar periods. A current publisher needs its own randomized trial before adopting the policy.

[Hiring research behind this study](https://galilio1208.github.io/Galilio1208/notes/market-research.html) · [Explore all 17 projects](https://galilio1208.github.io/Galilio1208/#library)
