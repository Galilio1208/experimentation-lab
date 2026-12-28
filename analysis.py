"""Estimate historical policy contrasts from aggregate randomized packages."""
import csv
import gzip
import hashlib
import io
import math
import re
import sqlite3
from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import NormalDist

from scipy.stats import chi2, t

from extract import ROOT, FIELDS
from pilot import READ_FLOOR, COMPLAINT_CAP

RELEASE = "629b6a2a600e493e44bddbac97947bd4478f46202f95807e1fae35054cf65050"
SPLITS = ("explore", "holdout")
SRM = .001
OUT = ROOT / "results"


def ledger():
    body = gzip.decompress((ROOT / "data/packages.csv.gz").read_bytes())
    if hashlib.sha256(body).hexdigest() != RELEASE:
        raise ValueError("Ledger checksum differs from the reviewed release")
    rows = csv.DictReader(io.StringIO(body.decode()))
    if rows.fieldnames != FIELDS:
        raise ValueError("Invalid ledger header")
    return rows


def prepare(rows):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE package (
        split TEXT CHECK(split IN ('explore','holdout')),
        arm_id INTEGER PRIMARY KEY CHECK(arm_id >= 0),
        test_id TEXT NOT NULL, created TEXT NOT NULL,
        image INTEGER CHECK(image >= -1), headline_id INTEGER CHECK(headline_id >= -1),
        chars INTEGER CHECK(chars >= 0 AND ((headline_id=-1) = (chars=0))),
        impressions INTEGER CHECK(impressions > 0),
        clicks INTEGER CHECK(clicks BETWEEN 0 AND impressions)
    ) STRICT""")
    def validated():
        for r in rows:
            if not re.fullmatch("[0-9a-f]{24}", r["test_id"]):
                raise ValueError("Invalid experiment key")
            date.fromisoformat(r["created"])
            yield tuple(r[k] if k in ("split","test_id","created") else int(r[k]) for k in FIELDS)
    db.executemany("INSERT INTO package VALUES (?,?,?,?,?,?,?,?,?)", validated())
    db.execute("CREATE INDEX by_test ON package(test_id, image, headline_id)")
    if db.execute("""SELECT 1 FROM package GROUP BY test_id
                     HAVING COUNT(DISTINCT split)>1 OR COUNT(*)<2 LIMIT 1""").fetchone():
        raise ValueError("A test crosses partitions or has fewer than two arms")
    if db.execute("""SELECT 1 FROM package GROUP BY test_id,headline_id
                     HAVING MIN(chars)<>MAX(chars) LIMIT 1""").fetchone():
        raise ValueError("Inconsistent wording length")
    db.executescript((ROOT / "sql/pairs.sql").read_text())
    return db


def classify(r, p):
    if r["risk"]:
        return "archive risk"
    if not r["complete"]:
        return "missing stimulus"
    if not r["gap"]:
        return "no comparable pair"
    if r["assigned"] < 5*r["arms"]:
        return "small expected count"
    if p < SRM:
        return "sample ratio"
    return "included"


def inspect(db):
    items = [dict(r) for r in db.execute("SELECT * FROM review ORDER BY split, started, test_id")]
    pvalues = chi2.sf([r["chi_square"] for r in items], [r["arms"]-1 for r in items])
    for r, p in zip(items, pvalues, strict=True):
        r["status"] = classify(r, p)
        r["srm_p"] = float(p)
        if r["gap"]:
            r["delta"] = 10000*(r["long_clicks"]/r["long_n"] - r["short_clicks"]/r["short_n"])
    return items


def summarize(rows, weighting="test"):
    """Mean within-test CTR difference, with uncertainty clustered by ISO week."""
    if weighting not in ("test", "traffic"):
        raise ValueError("Unknown weight")
    weights = [1 if weighting=="test" else r["short_n"]+r["long_n"] for r in rows]
    total = sum(weights)
    if not total:
        raise ValueError("No contrasts")
    short = sum(w*r["short_clicks"]/r["short_n"] for w,r in zip(weights,rows))/total
    long = sum(w*r["long_clicks"]/r["long_n"] for w,r in zip(weights,rows))/total
    effect = 10000*(long-short)
    scores = defaultdict(float)
    for w,r in zip(weights,rows):
        week = date.fromisoformat(r["started"]).isocalendar()[:2]
        scores[week] += w*(r["delta"]-effect)/total
    g = len(scores)
    if g < 2:
        raise ValueError("At least two distinct weeks required")
    se = math.sqrt(g/(g-1) * sum(s*s for s in scores.values()))
    half = float(t.ppf(.975,g-1))*se
    return dict(weighting=weighting, tests=len(rows), weeks=g,
                impressions=sum(r["short_n"]+r["long_n"] for r in rows),
                clicks=sum(r["short_clicks"]+r["long_clicks"] for r in rows),
                short_ctr=short, long_ctr=long, delta=effect, lower=effect-half,
                upper=effect+half, se=se, long_wins=sum(r["delta"]>0 for r in rows))


def summaries(items):
    output = []
    for split in SPLITS:
        kept = [r for r in items if r["split"]==split and r["status"]=="included"]
        for name, rows, weighting in [
            ("primary", kept, "test"),
            ("traffic", kept, "traffic"),
            ("wide", [r for r in kept if r["gap"]>=30], "test"),
            ("narrow", [r for r in kept if r["gap"]<30], "test"),
            ("stable", [r for r in kept if min(r["long_n"],r["short_n"])>=500], "test"),
            ("restore_srm", [r for r in items if r["split"]==split
                              and r["status"] in ("included","sample ratio")], "test")]:
            output.append(dict(split=split, view=name, **summarize(rows, weighting)))
    return output


def economics(row, cost=1000, pence=20, volume=10_000_000):
    """Illustrative launch economics. Historical traffic does not set future scale."""
    if not all(map(math.isfinite, [cost,pence,volume])) or min(pence,volume)<=0 or cost<0:
        raise ValueError("Check cost, volume and contribution")
    worth = volume/10000 * pence/100
    hurdle = cost/worth
    decision = "Pilot eligible" if row["lower"]>hurdle else "Hold"
    return dict(volume=volume, cost_gbp=cost, click_pence=pence, required=hurdle,
                net_gbp=row["delta"]*worth-cost, low_gbp=row["lower"]*worth-cost,
                high_gbp=row["upper"]*worth-cost, decision=decision)


def arm_size(p0, null_rate, alt_rate, power):
    def sd(p):
        return math.sqrt(p0*(1-p0) + p*(1-p))
    z = NormalDist().inv_cdf
    need = ((z(.975)*sd(null_rate) + z(power)*sd(alt_rate))/(alt_rate-null_rate))**2
    return math.ceil(need)


def plan(p0, hurdle, true_gain, power=.8):
    """Normal approximation to test a positive absolute risk difference margin."""
    null_rate, alt_rate = p0+hurdle/10000, p0+true_gain/10000
    if not (0 < p0 <= null_rate < alt_rate < 1 and .5 < power < 1):
        raise ValueError("The planned effect must exceed the hurdle and remain feasible")
    return dict(base_ctr=p0, required=hurdle, true_gain=true_gain,
                power=power, per_arm=arm_size(p0,null_rate,alt_rate,power))


def rollout_plan(p0):
    """Allow 20% total type II error across three required outcome tests."""
    # Qualified read and complaint rates are assumptions, absent from the archive.
    for metric,base,margin,actual,direction in [
            ("clicks",p0,5,10,1),
            ("qualified",.007,READ_FLOOR,0,1),
            ("complaints",.0002,COMPLAINT_CAP,0,-1)]:
        null = base+margin/10000
        alt = base+actual/10000
        assert direction*(actual-margin)>0
        power = 1-.2/3
        n = arm_size(base,null,alt,power)
        yield dict(metric=metric, base_rate=base, boundary=margin, assumed_gain=actual,
                   side="above" if direction>0 else "below", power=power, per_arm=n)


def screening(items):
    for split in SPLITS:
        rows = [r for r in items if r["split"]==split]
        for status in ["all","archive risk","missing stimulus","no comparable pair",
                       "small expected count","sample ratio","included"]:
            part = [r for r in rows if status=="all" or r["status"]==status]
            yield dict(split=split, status=status, tests=len(part),
                       packages=sum(r["arms"] for r in part),
                       all_arm_impressions=sum(r["assigned"] for r in part),
                       all_arm_clicks=sum(r["clicked"] for r in part))


def write_csv(path, records):
    rows = list(records)
    with path.open("w", newline="", encoding="utf-8") as dest:
        writer = csv.DictWriter(dest, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: format(v, ".10g") if isinstance(v,float) else v
                             for k,v in row.items()})


def main():
    db = prepare(ledger())
    items = inspect(db)
    db.close()
    results = summaries(items)
    main_result = next(r for r in results if r["split"]=="holdout" and r["view"]=="primary")
    OUT.mkdir(exist_ok=True)
    write_csv(OUT / "screening.csv", screening(items))
    write_csv(OUT / "effects.csv", results)
    write_csv(OUT / "pairs.csv", (r for r in items if r["status"] in ("included","sample ratio")))
    write_csv(OUT / "economics.csv", (economics(main_result,c,p) for c in [500,1000,2000]
                                      for p in [10,20,40]))
    write_csv(OUT / "design.csv", (plan(main_result["short_ctr"],5,x) for x in [6.3,8,10,15]))
    write_csv(OUT / "rollout.csv", rollout_plan(main_result["short_ctr"]))
    print(f'{len(items):,} tests screened, {main_result["tests"]:,} retained in holdout')
    print(f'Extra clicks per 10,000 = {main_result["delta"]:.2f} '
          f'({main_result["lower"]:.2f} to {main_result["upper"]:.2f})')


if __name__ == "__main__":
    main()
