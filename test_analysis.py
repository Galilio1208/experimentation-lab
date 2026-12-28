"""Release controls, hand-worked SQL contrasts and negative inputs."""
import math
import sqlite3
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import analysis as a
from dashboard import comparison, read
from extract import reduce_files
from pilot import difference, evaluate


def package(n, width, views=100, clicks=2, image=1, **kw):
    return dict(dict(split="holdout", arm_id=n, test_id="a"*24, created="2014-03-01",
                     image=image, headline_id=n, chars=width,
                     impressions=views, clicks=clicks), **kw)


def contrasts(rows):
    db = a.prepare(rows)
    try:
        return a.inspect(db)
    finally:
        db.close()


class InputTests(unittest.TestCase):
    def test_raw_hash_is_checked_before_parsing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"wrong.csv"
            path.write_text("invalid")
            with self.assertRaisesRegex(ValueError, "Unexpected"):
                reduce_files([path, path])

    def test_bad_counts_dates_and_keys(self):
        for bad in [package(1,50), package(2,40,views=0,clicks=0),
                    package(2,40,clicks=101), package(2,40,clicks=-1),
                    package(2,40,created="2014-02-29"), package(2,40,test_id="oops")]:
            with self.subTest(bad=bad), self.assertRaises((sqlite3.IntegrityError,ValueError)):
                contrasts([package(1,30), bad])

    def test_partition_leakage_and_orphans(self):
        for second in [package(2,50,split="explore"),package(2,50,test_id="b"*24),
                       package(2,50,headline_id=1)]:
            with self.assertRaises(ValueError):
                contrasts([package(1,30),second])

    def test_archive_boundaries_and_stimulus_exclusions(self):
        for d in ["2013-06-25","2014-01-10"]:
            record = contrasts([package(1,20,created=d),package(2,50)])[0]
            self.assertEqual(record["status"],"archive risk")
        for alternative,reason in [(package(2,60,image=-1),"missing stimulus"),
                                   (package(2,20),"no comparable pair"),
                                   (package(2,60,image=2),"no comparable pair")]:
            self.assertEqual(contrasts([package(1,20),alternative])[0]["status"],reason)

    def test_srm_detected_on_original_arms(self):
        r = contrasts([package(1,20,900),package(2,60,100)])[0]
        self.assertAlmostEqual(r["chi_square"],640)
        self.assertEqual(r["status"],"sample ratio")
        tiny = contrasts([package(1,20,3),package(2,60,3)])[0]
        self.assertEqual(tiny["status"],"small expected count")

    def test_pool_duplicates_before_rate_calculation(self):
        r = contrasts([package(1,20,clicks=1),package(2,20,clicks=3,headline_id=1),
                       package(3,60,clicks=4)])[0]
        self.assertEqual((r["short_n"],r["short_clicks"],r["long_n"]),(200,4,100))
        self.assertAlmostEqual(r["delta"],200)
        self.assertEqual((r["status"],r["srm_p"]),("included",1))

    def test_pair_selection_is_outcome_blind(self):
        rows = [package(1,10),package(2,30),package(3,25,image=3),
                package(4,80,image=3),package(5,80,image=3,clicks=99)]
        before = contrasts(rows)[0]
        after = contrasts([dict(r,clicks=100-r["clicks"]) for r in reversed(rows)])[0]
        self.assertEqual((before["short_id"],before["long_id"]),(3,4))
        self.assertEqual((after["short_id"],after["long_id"]),(3,4))


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = contrasts(a.ledger())
        cls.results = a.summaries(cls.items)
        cls.main = next(r for r in cls.results if r["split"]=="holdout" and r["view"]=="primary")

    def test_raw_totals_and_exclusive_screen(self):
        self.assertEqual(len(self.items),9744)
        self.assertEqual(sum(r["arms"] for r in self.items),45266)
        self.assertEqual(sum(r["assigned"] for r in self.items),161743720)
        self.assertEqual(sum(r["clicked"] for r in self.items),2440990)
        self.assertEqual(sum(r["status"]=="archive risk" for r in self.items),2109)
        self.assertEqual(sum(r["status"]=="sample ratio" for r in self.items),15)
        self.assertEqual(len({r["test_id"] for r in self.items}),9744)

    def test_primary_effect_and_draws(self):
        r = self.main
        self.assertEqual((r["tests"],r["weeks"],r["impressions"],r["clicks"]),
                         (2055,91,14930459,177983))
        self.assertEqual([round(r[k],2) for k in ("delta","lower","upper")],[6.30,3.56,9.05])
        self.assertAlmostEqual(10000*(r["long_ctr"]-r["short_ctr"]), r["delta"])
        self.assertEqual(r["long_wins"],1139)

    def test_results_and_static_chart(self):
        saved = read("effects")
        self.assertEqual(len(saved),12)
        for r,s in zip(self.results,saved,strict=True):
            self.assertEqual((r["split"],r["view"]),(s["split"],s["view"]))
            self.assertAlmostEqual(r["lower"],float(s["lower"]))
        svg = comparison(saved)
        ET.fromstring(svg)
        self.assertIn("+6.30",svg)
        self.assertEqual((a.OUT/"comparison.svg").read_text(),svg)
        html = (a.ROOT/"dashboard.html").read_text()
        self.assertNotIn("__PAYLOAD__",html)
        self.assertNotIn("<script src",html)

    def test_week_cluster_and_no_implicit_pooling(self):
        r = dict(short_clicks=1, short_n=100, long_n=100, started="2015-01-01")
        first = dict(r,long_clicks=1,delta=0)
        second = dict(r,long_clicks=3,delta=200,started="2015-01-11")
        pooled = a.summarize([first,first,second,second])
        self.assertAlmostEqual(pooled["delta"],100)
        self.assertAlmostEqual(pooled["se"],100)
        with self.assertRaises(ValueError):
            a.summarize([first,first])

    def test_alternative_views_reconcile(self):
        for split in a.SPLITS:
            group = {r["view"]:r for r in self.results if r["split"]==split}
            self.assertEqual(group["wide"]["tests"]+group["narrow"]["tests"],group["primary"]["tests"])
            self.assertGreater(group["restore_srm"]["tests"],group["primary"]["tests"])
            self.assertEqual(group["traffic"]["impressions"],group["primary"]["impressions"])

    def test_cost_gate_and_invalid_assumptions(self):
        default = a.economics(self.main)
        self.assertEqual((default["decision"],round(default["net_gbp"])),("Hold",261))
        self.assertEqual(a.economics(self.main,500)["decision"],"Pilot eligible")
        self.assertEqual(a.economics(dict(self.main,lower=5))["decision"],"Hold")
        for bad in (0,-1,math.inf,math.nan):
            with self.assertRaises(ValueError):
                a.economics(self.main,pence=bad)

    def test_design_requires_a_gain_above_hurdle(self):
        base = self.main["short_ctr"]
        self.assertEqual(a.plan(base,5,10)["per_arm"],742996)
        self.assertEqual(max(r["per_arm"] for r in a.rollout_plan(base)),4129754)
        for bad in [5,4,10000]:
            with self.assertRaises(ValueError):
                a.plan(base,5,bad)


class FutureTrialTests(unittest.TestCase):
    def setUp(self):
        # Artificial counts for software checks only.
        self.short = dict(arm="short",assigned=5_000_000,rendered=5_000_000,
                          clicked=58_000,qualified=35_000,complaints=1000)
        self.long = dict(self.short,arm="long",clicked=63_000)

    def test_joined_endpoint_decision(self):
        out = evaluate([self.short,self.long],10_000_000,5)
        self.assertEqual(out["action"],"Stage rollout")
        self.assertAlmostEqual(out["per_10000_assigned"]["clicked"]["delta"],10)
        for event, count in [("qualified",30000),("complaints",2000),("clicked",58000)]:
            scenario = dict(self.long, **{event:count})
            self.assertEqual(evaluate([self.short,scenario],10_000_000,5)["action"],"Hold")

    def test_zero_events_still_have_uncertainty(self):
        arm = dict(self.short,complaints=0)
        interval = difference(arm,arm,"complaints")
        self.assertLess(interval["lower"],0)
        self.assertGreater(interval["upper"],0)

    def test_invalid_pilot_and_early_look(self):
        for bad in [self.short, dict(self.long,qualified=100000),dict(self.long,clicked=-1),
                    dict(self.long,complaints="")]:
            with self.assertRaises(ValueError):
                evaluate([self.short,bad],10_000_000,5)
        with self.assertRaises(ValueError):
            evaluate([self.short,self.long],12_000_000,5)

    def test_detect_exposure_gap_and_assignment_imbalance(self):
        for bad in [dict(self.long,rendered=4_980_000),dict(self.long,assigned=5_050_000)]:
            out = evaluate([self.short,bad],self.short["assigned"]+bad["assigned"],5)
            self.assertIn("Investigate",out["action"])
            self.assertNotIn("gates",out)


if __name__=="__main__":
    unittest.main()
