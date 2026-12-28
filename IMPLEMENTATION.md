# Editorial experiment implementation and rollout

[Decision memo](README.md) · [Interactive case study](https://galilio1208.github.io/Galilio1208/cases/experiments.html) · [Dashboard](dashboard.html) · [Future trial evaluator](pilot.py)

## Executive decision

**Keep the current editorial workflow.** Historical tests favor the longer of two existing same-image options by 6.30 clicks per 10,000 impressions. At £0.20 per extra click over 10 million future impressions, the lower end of the 95% interval covers £713 of additional cost. A £1,000 review process leaves meaningful downside. A £500 process merits a controlled pilot if the audience and safety checks are feasible.

This is a retrospective analysis of a public archive. Costs, thresholds and responsibilities below are proposals for a publisher evaluating the policy. The historical experiment compared packages. A live product team would still have to validate its workflow and readers’ experience.

## Business requirements document

| ID | Decision requirement | Acceptance evidence | Proposed owner |
|---|---|---|---|
| BR1 | Select comparable choices without using their performance | A single same-image contrast per test, unchanged after swapping outcomes | Experiment analyst |
| BR2 | Detect assignment and data defects before estimating lift | Source checksums, disjoint test IDs, known-risk exclusions and original-arm allocation checks | Data engineering |
| BR3 | Give each tested story a comparable voice | Within-test differences, equal test weights and a separate traffic sensitivity | Analytics lead |
| BR4 | Connect uncertainty to a commercial hurdle | Adjustable cost and click value, signed net range and CSV export | Finance partner |
| BR5 | Prevent a click gain from overriding reading quality | A proposed fixed-horizon pilot with explicit stop and rollout rules | Editorial director |
| BR6 | Make the recommendation reproducible without a vendor account | Local SQL and Python rebuild, deterministic evidence files and an offline dashboard | Reporting engineer |

Out of scope are automatically writing headlines, choosing a universal character count, measuring long-term trust and claiming a realized financial return.

## Data architecture

```mermaid
flowchart LR
    A[OSF exploratory and holdout files] --> B[Check source digests]
    B --> C[Normalize stimulus IDs and retain arm counts]
    C --> D[Compressed package ledger]
    D --> E[Validate keys and load SQLite]
    E --> F[Screen all original arms]
    E --> G[Pool repeated wording and image pairs]
    G --> H[Choose one pair per test]
    F --> I[Join allocation checks to comparisons]
    H --> I
    I --> J[Weekly clusters and sensitivity views]
    J --> K[CSV evidence and decision scenarios]
    K --> L[Offline dashboard and SVG]
    K --> M[Proposed pilot design]
```

| Layer | Grain | Contract |
|---|---|---|
| [Reduced source](data/README.md) | One row per original package arm | Complete counts and distinct arm IDs. No source winner or significance fields |
| [Assignment and pair selection](sql/pairs.sql) | One row per test after selection | Every original test retains its screen status. A pair requires the same image and distinct headline lengths |
| [Screening ledger](results/screening.csv) | Partition × exclusion reason | The total row is a control total. Other categories are mutually exclusive |
| [Paired evidence](results/pairs.csv) | One row per eligible or SRM-flagged comparison | `assigned` includes every arm. `short_n` and `long_n` count only selected options. `delta` is extra clicks per 10,000 |
| [Effect estimates](results/effects.csv) | Partition × view | Views overlap. Combine neither their counts nor their effects |
| [Scenario table](results/economics.csv) | Cost × contribution assumption | The primary holdout result remains fixed |
| [Operational readout](pilot.py) | Two totals for a future visitor-level trial | No dependency on historical reader identities or clicks |

## Historical analysis contract

1. **Check assignment first.** The archive describes viewers as randomly assigned to headline and image packages within a test. The two source files have disjoint test IDs. Both cover a similar calendar period, so agreement across files is a replication check with shared historical conditions. Neither file is a later production cohort or a preregistered confirmation of this analysis.
2. **Apply known exclusions.** Remove a whole test if any package creation date is between 25 June 2013 and 10 January 2014 inclusive. The archive team documented [possible randomization problems](https://upworthy.natematias.com/2024-06-upworthy-archive-update.html) during this period. Then exclude tests with missing stimulus metadata or no same-image pair of unequal lengths.
3. **Check sample ratio mismatch.** Use all original package counts before grouping identical stimuli. For a test with `k` arms and `N` assigned impressions, the reference count is `N / k`. Require at least five expected impressions per arm. Compare the Pearson statistic with a chi-square distribution on `k − 1` degrees of freedom. Flag p below 0.001. Equal allocation is a diagnostic assumption because per-test assignment configurations are absent. A flag may occur by chance or by design. A pass cannot prove valid randomization.
4. **Select the comparison.** Normalize whitespace. Pool identical image and text combinations within each test by summing clicks and impressions. Choose the image with the widest character range, breaking ties by local image ID. Select its longest and shortest options, using the lowest original row ID to break length ties. No click count, traffic, editor choice or significance measure ranks the pairs.
5. **Estimate the effect.** In each test compute `10,000 × (long clicks / long impressions − short clicks / short impressions)`. Average these differences equally. This estimates a choice between available headline variants, conditional on the selected stories. A causal reading depends on valid assignment, comparable logging and no differential missing outcomes. Multiple features of wording change at once.
6. **Measure uncertainty.** Use the ISO week of the earliest package creation date. Normalize test weights to sum to one. For week `g`, sum `weight × (test effect − overall mean)` within that week to obtain `Sg`. The standard error is `sqrt(G / (G − 1) × sum(Sg²))`. Use Student’s t with `G − 1` degrees of freedom for a two-sided 95% interval. This permits dependence within weeks and assumes independent weeks. Repeat readers, campaigns spanning weeks, unknown stopping rules and measurement errors may violate that assumption.
7. **Challenge the result.** The traffic view weights each difference by its combined pair impressions. Other views omit thin pairs, restore SRM flags or split at a 30-character gap. Only the equal-weight holdout view drives the decision. The slices are exploratory and lack multiplicity adjustment.

## Measured quality results

The two input files contribute 45,266 packages, 9,744 tests, 161,743,720 assigned impressions and 2,440,990 clicks. There are zero overlapping test IDs, duplicate arm IDs or impossible click totals. The following counts use the first applicable exclusion.

| Test status | Exploration | Holdout |
|---|---:|---:|
| Original tests | 4,873 | 4,871 |
| Archive risk window | 1,050 | 1,059 |
| Missing headline or image metadata | 5 | 8 |
| No comparable pair | 1,836 | 1,744 |
| Insufficient expected count | 0 | 0 |
| Remaining SRM flags | 10 | 5 |
| **Included** | **1,972** | **2,055** |

The retained holdout tests had 34,207,706 impressions across all their arms. The selected pairs contain **14,930,459 impressions and 177,983 clicks** across 91 creation weeks. The two totals differ because tests can include additional images and headlines. Excluding four pairs with fewer than 500 impressions on either side reduces the mean from +6.30 to +6.22.

## Proposed launch workflow

```mermaid
flowchart TD
    A[Agree on audience and review costs] --> B{Lower bound covers cost?}
    B -- No --> C[Keep current process]
    B -- Yes --> D[Lock trial size and quality thresholds]
    D --> E[Randomize visitors and log assignment]
    E --> F[Wait for complete outcomes]
    F --> G{Assignment and rendering checks pass?}
    G -- No --> H[Investigate instrumentation]
    G -- Yes --> I{Click and quality gates pass?}
    I -- No --> C
    I -- Yes --> J[Stage rollout with a holdout]
    J --> K[Monitor reading quality and complaints]
```

### Prospective pilot contract

- **Population and variants.** Require two pre-approved choices sharing the image and placement. Exclude ineligible traffic and bots before randomization. Independently assign eligible visitors 1:1 to the shorter or longer headline before the first eligible slot. Persist the choice, count only that first slot per visitor, and prevent competing tests. A blocked or cluster-randomized design would require a different variance estimator.
- **Exposure.** Count every assignment even when rendering fails. Log successful renders separately. Never condition the primary analysis on clicking, successful rendering or subsequent reading. Pause on a logging outage or serious editorial incident.
- **Measurement.** Record a click on the assigned card within 30 minutes. A qualified read also requires at least 30 seconds of active reading within that window. Deduplicate complaints about the card per assigned visitor within 24 hours. Wait for all windows and ingestion delays to close before the single final analysis.
- **Integrity gates.** The final count must equal the locked total. Stop on SRM p below 0.001, either render rate below 99%, or a render-rate gap over 0.1 percentage points. Reconcile visitor IDs and follow-up completeness upstream. The aggregate evaluator cannot detect duplicate people or missing events hidden as zeros.
- **Commercial gate.** The lower 95% confidence limit for the long-minus-short click difference must exceed the agreed economic hurdle. The default hurdle is +5 per 10,000. Recompute and lock it before assignment if costs change.
- **Reading and safety gates.** Require a lower confidence limit above −2 qualified reads per 10,000 and an upper limit below +1 complaint per 10,000. Each comparison uses a Newcombe interval built from independent Wilson score limits. A rollout requires every gate to pass. No early efficacy decisions or subgroup exceptions.

### Sample size and feasibility

The [primary-only design](results/design.csv) uses the historical shorter rate of 1.165% as a planning baseline. To show that a true +10 gain clears a +5 hurdle at 80% power, the normal approximation requires 742,996 visitors per arm. At a true +6.30 gain, it requires 10,940,953 per arm. A trial close to break-even may be infeasible.

The [three-outcome design](results/rollout.csv) assumes +10 extra clicks, unchanged qualified reads at 0.70%, and unchanged complaints at 0.02%. The latter rates are assumptions. Allowing each outcome at most one third of the 20% type II error budget gives approximately 93.33% power per endpoint. Qualified reading drives the illustrative requirement of **4,129,754 visitors per arm**. This calculation assumes independent visitors, equal expected allocation and fixed baseline rates. It excludes operational failures. Simulate the final gates with current rates before approving a sample. The pilot population is separate from the 10 million future impressions in the cost scenario.

For a future readout, use a private, audited CSV with exactly two rows. The header is `arm,assigned,rendered,clicked,qualified,complaints`. Arm names are `short` and `long`. Counts are nonnegative integers for distinct assigned visitors. No customer identifiers are needed. With the illustrative design, the command would be

```bash
python pilot.py /private/pilot-outcomes.csv --planned-total 8259508 --hurdle 5
```

No operational outcomes are included. Artificial test fixtures verify behavior without representing additional experiments.

## User acceptance and release

| Check | Expected behavior | Reviewer |
|---|---|---|
| Submit a duplicate arm or a test in both files | Reject the ledger before fitting any comparison | Data engineering |
| Reverse all toy click outcomes | Preserve selected image and option IDs | Analytics lead |
| Open the dashboard at default settings | +6.30 clicks per 10,000, £261 expected net, hold | Finance |
| Choose £500 review | +2.50 hurdle, £761 expected net, pilot eligible | Product owner |
| Choose the large-gap holdout slice | Export 685 paired tests while the top decision stays fixed | Reporting engineer |
| Submit an early pilot readout or invalid event nesting | Reject the file | Experiment lead |
| Pass the click hurdle and fail reading quality | Hold the rollout | Editorial director |

Run the [local rebuild](README.md#reproduce-locally) and all 18 automated tests. The optional [browser checks](check_dashboard.py) exercise controls, filtered exports and layouts from 320 to 1440 pixels. With Playwright installed, use an existing Chromium executable via `CHROMIUM_PATH` or install its managed browser.

```bash
python -m pip install playwright
python -m playwright install chromium
python check_dashboard.py
```

| Stage | Accountable role | Exit condition |
|---|---|---|
| 1. Reconcile | Data lead | Confirm source versions, assignment settings and exclusions |
| 2. Validate economics | Finance | Approve incremental review cost, contribution, current traffic and test budget |
| 3. Shadow logging | Engineering | Run an A/A check, verify one row per assigned visitor and full event coverage |
| 4. Controlled pilot | Product and editorial leads | Lock design, complete follow-up and evaluate all gates |
| 5. Limited rollout | Editorial director | Review quality at 10% then 50% traffic while maintaining a holdout. Restore the prior policy on safety failures |

Archive the test plan, release version, exceptions and signed decision. The public archive supports the historical comparison only. The proposed future workflow requires its own instrumentation, consent review and governance.
