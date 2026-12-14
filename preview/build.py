"""Build the offline report from the published SQL and model extracts."""

from pathlib import Path
import csv
import json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def report():
    def read(name):
        with (ROOT / "analysis" / f"{name}.csv").open(encoding="utf8", newline="") as f:
            return list(csv.DictReader(f))

    stats = {n: read(n) for n in ("cohorts", "monthly", "models")}
    stats["customers"] = [
        [row["customer"], row["market"], row["segment"]]
        + [
            int(row[k])
            for k in (
                "spend",
                "inactive",
                "risk_rank",
                "balanced_rank",
                "recency_rank",
                "spend_rank",
            )
        ]
        for row in read("customers")
    ]
    payload = json.dumps(stats, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return (HERE / "template.html").read_text(encoding="utf8").replace("___DATA___", payload)


if __name__ == "__main__":
    (HERE / "index.html").write_text(report(), encoding="utf8", newline="\n")
