# Source and transformation record

Cornell University publishes the [Upworthy Research Archive](https://upworthy.natematias.com/) under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Attribution belongs to J. Nathan Matias, Kevin Munger, Marianne Aubin Le Quéré and Charles Ebersole, [Scientific Data (2021)](https://doi.org/10.1038/s41597-021-00934-7). The archive’s [field definitions](https://upworthy.natematias.com/about-the-archive) and [June 2024 correction](https://upworthy.natematias.com/2024-06-upworthy-archive-update.html) inform the analysis. This study has no affiliation with the publisher or authors.

## Optional raw rebuild

The offline release includes a reduced [package ledger](packages.csv.gz). To derive it independently, download the two public files from the [OSF archive](https://osf.io/jd64p/) and save them locally as `explore.csv` and `holdout.csv`. Run from the repository root.

```bash
python extract.py explore.csv holdout.csv
python analysis.py
python dashboard.py
python -m unittest -v
```

| Archive partition | Packages | Source SHA-256 |
|---|---:|---|
| [Exploratory](https://osf.io/download/3vqmp/) | 22,666 | `8368313b060f4015a0c6fb34e6d788163cee29554144aba9390b14922eb9d8ce` |
| [Holdout](https://osf.io/download/ynf3k/) | 22,600 | `93832660b831aca16bbe314c60dba4a6815b0a5f9cdded1217671cfbfa5186ea` |

The [extractor](../extract.py) stops on a byte mismatch. Both digests match the [OSF file metadata](https://api.osf.io/v2/nodes/jd64p/files/osfstorage/608ff5fd6801ab02932a448f/). The uncompressed ledger digest is `629b6a2a600e493e44bddbac97947bd4478f46202f95807e1fae35054cf65050`. Compression metadata can vary by platform.

## Changes from source

One row represents one randomized package arm. All 45,266 rows remain. The ledger omits headline text, article fields, social metadata, editor selections and the publisher's undocumented significance measure. Grouping happens within each test. The same wording or image in another test receives a different local ID.

| Column | Meaning |
|---|---|
| `split` | OSF source partition |
| `arm_id` | Original numeric CSV index, unique across these two files |
| `test_id` | Archive `clickability_test_id` |
| `created` | Calendar date from `created_at`, with no timezone conversion |
| `image` | First encountered row ID for this test and `eyecatcher_id`, or −1 when missing |
| `headline_id` | First encountered row ID for this test and normalized headline, or −1 when missing |
| `chars` | Unicode code points after trimming and collapsing whitespace to one space |
| `impressions`, `clicks` | Original arm totals, before any screening or pooling |

The pinned files predate the added archive risk indicator. We apply its documented inclusive dates directly to package creation dates. The original assignment timestamps, reader identifiers, render events, reading time, complaint events and financial outcomes are unavailable. The release contains no visitor-level data.
