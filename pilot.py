"""Evaluate a future fixed-horizon launch file. No live outcomes are included."""
import argparse
import csv
import json
import math
from statistics import NormalDist

FIELDS = ["arm","assigned","rendered","clicked","qualified","complaints"]
READ_FLOOR = -2.0   # Per 10,000 assigned visitors. Proposed policy values.
COMPLAINT_CAP = 1.0


def wilson(events, n):
    """Two-sided 95% Wilson score limits for one proportion."""
    z = NormalDist().inv_cdf(.975)
    p = events/n
    centre = (p + z*z/(2*n)) / (1+z*z/n)
    half = z * math.sqrt((p*(1-p)+z*z/(4*n))/n) / (1+z*z/n)
    return max(0,centre-half), min(1,centre+half)


def difference(a, b, field):
    """Newcombe hybrid score interval for two independent proportions."""
    pa, pb = a[field]/a["assigned"], b[field]/b["assigned"]
    la, ua = wilson(a[field], a["assigned"])
    lb, ub = wilson(b[field], b["assigned"])
    delta = pa-pb
    return dict(delta=10000*delta, lower=10000*(delta-math.hypot(pa-la,ub-pb)),
                upper=10000*(delta+math.hypot(ua-pa,pb-lb)))


def evaluate(rows, planned_total, hurdle):
    """Use assignment denominators, including render failures, at the locked readout."""
    if not math.isfinite(hurdle) or not 0 <= hurdle < 10000:
        raise ValueError("Specify a feasible, nonnegative click hurdle")
    if len(rows)!=2 or {r["arm"] for r in rows}!={"short","long"}:
        raise ValueError("Supply one short and one long arm")
    data = {}
    for r in rows:
        if set(r)!=set(FIELDS) or not all(str(r[k]).isdecimal() for k in FIELDS[1:]):
            raise ValueError("Expected complete integer totals")
        s = {k:int(r[k]) for k in FIELDS[1:]}
        if not (s["assigned"] >= s["rendered"] >= s["clicked"] >= s["qualified"]
                and s["complaints"]<=s["assigned"] and s["assigned"]>=10):
            raise ValueError("Check counts and event nesting")
        data[r["arm"]] = s
    a,b = data["long"],data["short"]
    n = a["assigned"]+b["assigned"]
    if n!=planned_total:
        raise ValueError("Only evaluate the locked final sample")
    ratio_p = math.erfc(abs(a["assigned"]-b["assigned"])/math.sqrt(2*n))
    renders = [x["rendered"]/x["assigned"] for x in (a,b)]
    if ratio_p < .001 or min(renders)<.99 or abs(renders[0]-renders[1])>.001000000001:
        return dict(action="Investigate assignment or rendering", srm_p=ratio_p, render_rates=renders)
    results = {k:difference(a,b,k) for k in ("clicked","qualified","complaints")}
    gates = {"commercial":results["clicked"]["lower"]>hurdle,
             "reading":results["qualified"]["lower"]>READ_FLOOR,
             "safety":results["complaints"]["upper"]<COMPLAINT_CAP}
    return dict(action="Stage rollout" if all(gates.values()) else "Hold",
                srm_p=ratio_p, render_rates=renders, hurdle=hurdle, gates=gates,
                per_10000_assigned=results)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file")
    parser.add_argument("--planned-total", required=True, type=int)
    parser.add_argument("--hurdle", required=True, type=float)
    args = parser.parse_args()
    with open(args.file, newline="", encoding="utf-8") as src:
        result = evaluate(list(csv.DictReader(src)), args.planned_total, args.hurdle)
    print(json.dumps(result, indent=2))
