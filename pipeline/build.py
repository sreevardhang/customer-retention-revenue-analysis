"""Run SQL, fit two models, and replay a fixed-capacity outreach decision."""

from contextlib import closing
import csv
from datetime import date, timedelta
import json
from pathlib import Path
import sqlite3

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score, average_precision_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
VAL, TEST = "2011-06-01", "2011-09-01"
SEED, CAP = 174, 250


def warehouse(db):
    def sql(name):
        return (ROOT / "sql" / name).read_text(encoding="utf8")

    db.executescript(sql("01_invoices.sql"))
    with (ROOT / "data/invoices.csv").open(encoding="utf8", newline="") as file:
        rows = csv.reader(file)
        assert next(rows) == [r[1] for r in db.execute("PRAGMA table_info(invoices)")]
        db.executemany("INSERT INTO invoices VALUES(?,?,?,?,?,?,?)", rows)
    starts = [f"{2010 + i // 12}-{i % 12 + 1:02d}-01" for i in range(5, 18)] + [TEST]
    db.executemany("INSERT INTO cutoffs VALUES(?)", [(s,) for s in starts])
    db.executescript(sql("02_retention.sql"))
    db.executescript(sql("03_snapshots.sql"))
    db.commit()


def matrix(d):
    """No account ID, future spend, label, or calendar ID enters a model."""
    return pd.DataFrame(
        {
            "recency": d.recency,
            "log_orders": np.log1p(d.orders),
            "log_spend": np.log1p(d.spend / 100),
            "log_basket": np.log1p(d.spend / d.orders / 100),
            "credit_ratio": (d.credits / d.spend).clip(upper=1),
            "orders_30": d.orders_30,
            "share_90": d.spend_90 / d.spend,
            "active_months": d.months_active,
            "span_days": d.oldest - d.recency,
            "uk": (d.market == "UK").astype(int),
        }
    )


def evaluate(panel, cutoff):
    last = (date.fromisoformat(cutoff) - timedelta(days=90)).isoformat()
    train = panel[panel.as_of <= last]
    test = panel[panel.as_of == cutoff].copy().reset_index(drop=True)
    models = {
        "Logistic regression": make_pipeline(
            StandardScaler(), LogisticRegression(C=1, max_iter=1000)
        ),
        "Random forest": RandomForestClassifier(
            n_estimators=220, max_depth=9, min_samples_leaf=40, random_state=SEED, n_jobs=1
        ),
    }
    scores = {"Recency": test.recency.to_numpy()}
    for name, model in models.items():
        model.fit(matrix(train), train.inactive)
        scores[name] = model.predict_proba(matrix(test))[:, 1]
    y = test.inactive.to_numpy()
    metrics = []
    for name, pred in scores.items():
        idx = np.argsort(-pred, kind="stable")[:CAP]
        metrics.append(
            dict(
                cutoff=cutoff,
                last_train=train.as_of.max(),
                train_rows=len(train),
                customers=len(y),
                model=name,
                prevalence=y.mean(),
                auc=roc_auc_score(y, pred),
                average_precision=average_precision_score(y, pred),
                brier=None if name == "Recency" else brier_score_loss(y, pred),
                precision_250=y[idx].mean(),
            )
        )
    return pd.DataFrame(metrics), test, scores


def replay(scored):
    # Most-likely inactivity and most historical spending are different objectives.
    # Only features available at the cutoff determine the priority order.
    scored["recency_band"] = pd.cut(
        scored.recency,
        [0, 30, 60, 90, 120, 150, 180],
        labels=["001–030", "031–060", "061–090", "091–120", "121–150", "151–180"],
    )
    scored["risk_rank"] = scored.risk.rank(ascending=False, method="first").astype(int)
    scored["risk_band"] = pd.cut(
        scored.risk,
        [0, 0.2, 0.4, 0.6, 0.8, 1],
        right=False,
        labels=["0–20%", "20–40%", "40–60%", "60–80%", "80–100%"],
    )
    scored["exposure"] = (scored.spend * scored.risk).round().astype(int)
    scored["pool"] = (scored.risk_rank <= len(scored) // 2).astype(int)
    paths = {
        "Recency": ["recency"],
        "Risk": ["risk"],
        "Spend": ["spend"],
        "Balanced": ["pool", "exposure"],
    }
    records = []
    for policy, order in paths.items():
        chosen = scored.sort_values(order + ["customer"], ascending=[False] * len(order) + [True])
        scored.loc[:, policy.lower() + "_rank"] = pd.Series(
            range(1, len(chosen) + 1), index=chosen.index
        )
        for capacity in (100, 250, 500):
            head = chosen.head(capacity)
            records.append(
                dict(
                    policy=policy,
                    capacity=capacity,
                    inactive=head.inactive.sum(),
                    precision=head.inactive.mean(),
                    lift=head.inactive.mean() / scored.inactive.mean(),
                    history_pence=head.spend.sum(),
                    inactive_history_pence=head.loc[head.inactive == 1, "spend"].sum(),
                )
            )
    scored["priority"] = np.where(scored.balanced_rank <= CAP, "Top 250", "Other")
    return pd.DataFrame(records)


def uncertainty(scored, draws=1000):
    """Paired customer bootstrap. Conditions on the fitted model and this calendar window."""
    from scipy.stats import rankdata

    def auc(labels, score):
        n = labels.sum()
        return (rankdata(score)[labels].sum() - n * (n + 1) / 2) / (n * (len(labels) - n))

    y = scored.inactive.to_numpy(dtype=bool)
    score, days = scored.risk.to_numpy(), scored.recency.to_numpy()
    rng = np.random.default_rng(SEED)
    results = []
    for _ in range(draws):
        idx = rng.integers(0, len(y), size=len(y))
        a = auc(y[idx], score[idx])
        results.append([a, a - auc(y[idx], days[idx])])
    bounds = np.quantile(results, [0.025, 0.975], axis=0)
    return pd.DataFrame(
        dict(metric=["selected_auc", "auc_gain_vs_recency"], low=bounds[0], high=bounds[1])
    )


def build(out=ROOT / "analysis", database=ROOT / "build" / "retail.sqlite"):
    out.mkdir(exist_ok=True, parents=True)
    database.parent.mkdir(exist_ok=True, parents=True)

    def export(name, data):
        data.to_csv(
            out / f"{name}.csv",
            index=False,
            encoding="utf8",
            lineterminator="\n",
            float_format="%.8f",
        )

    with closing(sqlite3.connect(":memory:")) as db:
        warehouse(db)
        panel = pd.read_sql_query(
            """SELECT * FROM features JOIN outcomes USING(as_of,customer)
                                    ORDER BY as_of,customer""",
            db,
        )
        assert len(panel) == db.execute("SELECT COUNT(*) FROM features").fetchone()[0]
        monthly = pd.read_sql_query("SELECT * FROM monthly ORDER BY month,market", db)
        cohorts = pd.read_sql_query("SELECT * FROM retention ORDER BY cohort,market,age", db)
        export("monthly", monthly)
        export("cohorts", cohorts)
        with closing(sqlite3.connect(database)) as disk:
            db.backup(disk)
    val, _, _ = evaluate(panel, VAL)
    # Lock the model family by validation AUC before scoring the out-of-time test set.
    winner = val[val.model != "Recency"].sort_values("auc", ascending=False).iloc[0].model
    test, scored, predictions = evaluate(panel, TEST)
    scored["risk"] = predictions[winner].round(8)
    policies = replay(scored)
    metrics = pd.concat([val, test], ignore_index=True)
    export("models", metrics)
    export("customers", scored)
    export("strategies", policies)
    export("intervals", uncertainty(scored))
    calibration = (
        scored.groupby("risk_band", observed=True)
        .agg(
            buyers=("customer", "size"),
            mean_prediction=("risk", "mean"),
            observed_inactivity=("inactive", "mean"),
        )
        .reset_index()
    )
    export("calibration", calibration)
    segment = (
        scored.assign(inactive_history=scored.spend * scored.inactive)
        .groupby("segment")
        .agg(
            buyers=("customer", "size"),
            inactive=("inactive", "sum"),
            inactive_rate=("inactive", "mean"),
            prior_pence=("spend", "sum"),
            inactive_prior_pence=("inactive_history", "sum"),
            next_pence=("next_spend", "sum"),
            mean_risk=("risk", "mean"),
        )
        .reset_index()
    )
    export("segments", segment)
    summary = {
        "winner": winner,
        "cutoff": TEST,
        "capacity": CAP,
        "buyers": int(cohorts.loc[cohorts.age == 0, "base"].sum()),
        "net_pence": int(monthly.net_pence.sum()),
        "eligible": len(scored),
        "inactive": int(scored.inactive.sum()),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf8")
    print(summary)
    print(metrics.to_string(index=False))
    print(policies[policies.capacity == CAP].to_string(index=False))
    print(segment.to_string(index=False))


if __name__ == "__main__":
    build()
