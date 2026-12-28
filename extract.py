"""Build the normalized arm ledger from two checksum-verified OSF files."""
import argparse
import csv
import gzip
import hashlib
import io
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES = {
    "explore": ("3vqmp", "8368313b060f4015a0c6fb34e6d788163cee29554144aba9390b14922eb9d8ce"),
    "holdout": ("ynf3k", "93832660b831aca16bbe314c60dba4a6815b0a5f9cdded1217671cfbfa5186ea"),
}
FIELDS = "split,arm_id,test_id,created,image,headline_id,chars,impressions,clicks".split(",")


def reduce_files(paths):
    """Use IDs for repeated titles and images. No editorial outcome fields enter."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS)
    for split, path in zip(FILES, paths, strict=True):
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != FILES[split][1]:
            raise ValueError(f"Unexpected {split} source. Review the OSF version before continuing.")
        images, headlines = {}, {}
        for r in csv.DictReader(io.StringIO(raw.decode("utf-8"), newline="")):
            text = " ".join(r["headline"].split())
            image = r["eyecatcher_id"].strip()
            test = r["clickability_test_id"]
            arm = int(r[""])
            # First physical row with this stimulus provides a stable local label.
            writer.writerow([split, arm, test, r["created_at"][:10],
                             images.setdefault((test, image), arm) if image else -1,
                             headlines.setdefault((test, text), arm) if text else -1,
                             len(text), r["impressions"], r["clicks"]])
    return out.getvalue().encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("explore", type=Path)
    parser.add_argument("holdout", type=Path)
    args = parser.parse_args()
    ledger = reduce_files((args.explore, args.holdout))
    with gzip.GzipFile(ROOT / "data/packages.csv.gz", "wb", mtime=0) as output:
        output.write(ledger)
    print("Uncompressed ledger SHA-256", hashlib.sha256(ledger).hexdigest())
