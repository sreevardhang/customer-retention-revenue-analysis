"""Checks on the published study, including independent reconstruction of the holdout."""

import base64
import csv
import gzip
import io
import json
from pathlib import Path
import re
import sqlite3
import unittest
from zipfile import ZipFile

import pandas as pd
from sklearn.metrics import roc_auc_score

from pipeline.build import matrix, replay, warehouse
from preview.build import report

ROOT = Path(__file__).resolve().parents[1]


def frame(name):
    return pd.read_csv(ROOT / "analysis" / f"{name}.csv")


class RetailChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = sqlite3.connect(":memory:")
        cls.addClassCleanup(cls.db.close)
        warehouse(cls.db)
        cls.buyers = frame("customers")
        cls.cohorts = frame("cohorts")

    def test_input_audit(self):
        d = json.loads((ROOT / "data/audit.json").read_text())
        exclusions = sum(
            d[k]
            for k in (
                "overlapping_sheet",
                "partial_december",
                "no_customer",
                "non_product_code",
                "nonpositive_price_or_zero_units",
            )
        )
        self.assertEqual(d["source_lines"], 1067371)
        n, lines, accounts = self.db.execute(
            "SELECT COUNT(*),SUM(lines),COUNT(DISTINCT customer) FROM invoices"
        ).fetchone()
        self.assertEqual(
            (n, lines, accounts),
            (d["invoices"], d["sales_lines"] + d["credit_lines"], d["accounts"]),
        )
        self.assertEqual(d["source_lines"] - exclusions, lines)

    def test_invoice_totals(self):
        m = frame("monthly")
        self.assertTrue((m.gross_pence - m.credits_pence == m.net_pence).all())
        self.assertEqual(m.month.nunique(), 24)
        self.assertEqual((m.purchases.sum(), m.net_pence.sum()), (35818, 1607279761))
        self.assertEqual(
            self.db.execute("SELECT SUM(gross_pence-credits_pence) FROM invoices").fetchone()[0],
            m.net_pence.sum(),
        )
        self.assertEqual(self.cohorts.gross_pence.sum(), m.gross_pence.sum())

    def test_cohorts_and_censoring(self):
        d = self.cohorts
        self.assertTrue((d.active <= d.base).all())
        self.assertTrue((d[d.age == 0].active == d[d.age == 0].base).all())
        self.assertEqual(d[d.age == 0].base.sum(), 5824)
        self.assertEqual(len(d), 600)
        self.assertEqual(d[d.cohort == "2011-11"].age.max(), 0)
        self.assertEqual((d[d.age == 6].active.sum(), d[d.age == 6].base.sum()), (1088, 4908))
        self.assertTrue((d.month <= "2011-11").all())

    def test_holdout_is_forward_looking(self):
        # Compute the full test population using literal independent calendar boundaries.
        expected = pd.read_sql_query(
            """
          SELECT customer, COUNT(*) AS orders, SUM(gross_pence) AS spend,
                 CAST(julianday('2011-09-01')-julianday(MAX(day)) AS INTEGER) AS recency
          FROM invoices WHERE day BETWEEN '2011-03-05' AND '2011-08-31' AND gross_pence>0
          GROUP BY customer ORDER BY customer
        """,
            self.db,
        )
        pd.testing.assert_frame_equal(expected, self.buyers[expected.columns], check_dtype=False)
        future = dict(
            self.db.execute("""SELECT customer,SUM(gross_pence) FROM invoices
                       WHERE day BETWEEN '2011-09-01' AND '2011-11-29' GROUP BY customer""")
        )
        for b in self.buyers.itertuples():
            self.assertEqual(future.get(b.customer, 0), b.next_spend)
            self.assertEqual(b.inactive, int(b.next_spend == 0))

    def test_no_future_fields(self):
        b = self.buyers
        changed = b.assign(inactive=1 - b.inactive, next_spend=0, customer="replacement")
        pd.testing.assert_frame_equal(matrix(b), matrix(changed))
        altered = b.assign(inactive=1 - b.inactive, next_spend=0)
        replay(altered)
        for col in ["recency_rank", "balanced_rank", "risk_rank", "spend_rank"]:
            self.assertListEqual(b[col].tolist(), altered[col].tolist())

    def test_temporal_splits_and_model_choice(self):
        scores = frame("models")
        self.assertTrue(
            (
                pd.to_datetime(scores.last_train) + pd.Timedelta(days=90)
                <= pd.to_datetime(scores.cutoff)
            ).all()
        )
        winner = scores[scores.cutoff == "2011-06-01"].sort_values("auc").iloc[-1].model
        self.assertEqual(winner, "Logistic regression")
        self.assertAlmostEqual(roc_auc_score(self.buyers.inactive, self.buyers.risk), 0.73295639, 6)
        self.assertAlmostEqual(
            roc_auc_score(self.buyers.inactive, self.buyers.recency), 0.65714258, 6
        )
        self.assertEqual(self.buyers.inactive.sum(), 1088)

    def test_decision_lists(self):
        b = self.buyers
        for stat in frame("strategies").itertuples():
            ranks = b[stat.policy.lower() + "_rank"]
            self.assertListEqual(sorted(ranks), list(range(1, len(b) + 1)))
            subset = b[(ranks <= stat.capacity) & (b.inactive == 1)]
            self.assertEqual(len(subset), stat.inactive)
            self.assertEqual(subset.spend.sum(), stat.inactive_history_pence)
        top = b[b.priority == "Top 250"]
        self.assertEqual(
            (len(top), top.inactive.sum(), top[top.inactive == 1].spend.sum()), (250, 128, 9113450)
        )
        self.assertEqual(b[b.risk_rank <= 250].inactive.sum(), 165)

    def test_browser_export(self):
        self.assertEqual(report(), (ROOT / "preview/index.html").read_text(encoding="utf8"))

    def test_power_bi(self):
        path = ROOT / "powerbi"
        with ZipFile(path / "Retention.pbix") as z:
            self.assertIsNone(z.testzip())
            self.assertGreater(z.getinfo("DataModel").file_size, 0)
            self.assertEqual(len([n for n in z.namelist() if n.endswith("/page.json")]), 3)
            self.assertEqual(len([n for n in z.namelist() if n.endswith("/visual.json")]), 36)
        content = json.loads((path / "Retention.SemanticModel/model.bim").read_text())
        tables = content["model"]["tables"]
        self.assertEqual(sum(len(t["measures"]) for t in tables), 20)
        extracted = {}
        for t in tables:
            expr = "\n".join(t["partitions"][0]["source"]["expression"])
            data = "".join(re.findall(r'^ +"([A-Za-z0-9+/=]+)"', expr, re.M))
            raw = gzip.decompress(base64.b64decode(data)).decode("utf8")
            extracted[t["name"]] = list(csv.DictReader(io.StringIO(raw)))
        self.assertEqual(
            [len(extracted[k]) for k in ("Sales", "Cohorts", "Buyers")], [48, 600, 2768]
        )
        self.assertEqual(
            sum(int(r["Gross pence"]) - int(r["Credit pence"]) for r in extracted["Sales"]),
            1607279761,
        )
        for r, b in zip(extracted["Buyers"], self.buyers.itertuples(), strict=True):
            self.assertEqual(
                (r["Account"], int(r["Prior pence"]), float(r["Score"]), int(r["Inactive flag"])),
                (b.customer, b.spend, b.risk, b.inactive),
            )
        self.assertEqual(
            sum(int(r["Active"]) for r in extracted["Cohorts"] if r["Age"] == "1"), 1315
        )


if __name__ == "__main__":
    unittest.main()
