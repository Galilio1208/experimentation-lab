"""Build a self-contained HTML dashboard and a GitHub-compatible chart."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"


def read(name):
    with (OUT / (name + ".csv")).open() as source:
        return list(csv.DictReader(source))


def comparison(effects):
    panel = ['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1040 456" width="1040" height="456" role="img" aria-labelledby="title desc">
<title id="title">The average gain clears zero but its lower bound misses the economic hurdle</title>
<desc id="desc">Additional clicks per 10,000 impressions comparing the longest and shortest same-image options. Horizontal lines show week-clustered 95% intervals.</desc>
<rect width="1040" height="456" rx="20" fill="#102b3a"/>
<g font-family="Arial, sans-serif" fill="#fcfbf3">
<text x="40" y="46" font-size="16" fill="#71e2c5" font-weight="bold" letter-spacing="2">HEADLINE EXPERIMENTS   /   LAUNCH REVIEW</text>
<text x="40" y="96" font-size="32" font-weight="bold">More clicks, with a risk of missing the target</text>
<text x="40" y="132" font-size="19" fill="#cad9de">Extra clicks per 10,000 impressions for the longer option  ·  95% intervals</text>''']
    x = lambda value: 275 + 49*value
    for tick in (0,2,4,6,8,10):
        panel.append(f'<path d="M{x(tick)} 188v162" stroke="#355362"/><text x="{x(tick)}" y="377" fill="#bfced5" text-anchor="middle" font-size="17">{tick}</text>')
    panel.append(f'<path d="M{x(5)} 188v162" stroke="#ffc48a" stroke-width="3" stroke-dasharray="6 5"/><text x="{x(5)}" y="175" text-anchor="middle" fill="#ffc48a" font-size="17">Target +5</text>')
    for i,(label,split,view) in enumerate([("Holdout","holdout","primary"),("Traffic weighted","holdout","traffic"),("Exploration","explore","primary")]):
        r = next(e for e in effects if e["split"]==split and e["view"]==view)
        d,lo,hi = [float(r[k]) for k in ("delta","lower","upper")]
        y = 215 + 55*i
        color = "#71e2c5" if not i else "#d2e1eb"
        panel.extend([
            f'<text x="40" y="{y+7}" fill="{color}" font-size="21" font-weight="bold">{label}</text>',
            f'<path d="M{x(lo):.1f} {y}H{x(hi):.1f} M{x(lo):.1f} {y-7}v14 M{x(hi):.1f} {y-7}v14" stroke="{color}" stroke-width="4"/>',
            f'<circle cx="{x(d):.1f}" cy="{y}" r="9" fill="{color}" stroke="#102b3a" stroke-width="3"/>',
            f'<text x="806" y="{y+6}" font-size="18" fill="{color}"><tspan font-weight="bold">+{d:.2f}</tspan>  [{lo:.2f}, {hi:.2f}]</text>'])
    panel.append('''<text x="40" y="425" fill="#bed6dc" font-size="16">Upworthy Research Archive  ·  Same-image comparisons  ·  Illustrative hurdle based on £1,000 at 20p per click</text></g></svg>''')
    return "\n".join(panel)+"\n"


def build():
    keys = ["test_id","started","short_len","long_len","short_n","long_n",
            "short_clicks","long_clicks","srm_p","arms","status","delta"]
    groups = {"holdout": [], "explore": []}
    for row in read("pairs"):
        groups[row["split"]].append([row[k] if k in ("test_id","started","status")
                                     else float(row[k]) for k in keys])
    effects = read("effects")
    data = {"keys": keys, "groups": groups, "effects": effects}
    template = (ROOT / "assets/template.html").read_text(encoding="utf-8")
    assert template.count("__PAYLOAD__")==1
    encoded = json.dumps(data,separators=(",",":")).replace("<", "\\u003c")
    (ROOT / "dashboard.html").write_text(template.replace("__PAYLOAD__",encoded),encoding="utf-8")
    (OUT / "comparison.svg").write_text(comparison(effects),encoding="utf-8")


if __name__ == "__main__":
    build()
