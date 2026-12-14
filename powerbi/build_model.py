"""Embed the local SQL export in a portable three-table Power BI model.

Run with Python 3.10+ after rebuilding the data mart. Uses only the standard
library. The Power Query sources are literal gzip CSVs. Refresh is offline.
"""

import base64
import csv
import gzip
import io
import json
from pathlib import Path
import uuid

HERE = Path(__file__).resolve().parent
MODEL = HERE / "Retention.SemanticModel"
NAMESPACE = uuid.UUID("f87021d4-e8f2-4c0b-9664-d818495cf81c")
GBP = '"£"#,0;("£"#,0);"£"0'
NUMBER = "#,0"
HOURS = "#,0.0;(#,0.0);0.0"
PERCENT = "0.0%;(0.0%);0.0%"
TEXT = "string"
CASH = "decimal"
INT = "int64"


def tag(key):
    return str(uuid.uuid5(NAMESPACE, key))


def m_query(columns, records):
    """Use a self-contained, typed source. Limit text literals to 12k bytes."""
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(k for k, _ in columns)
    writer.writerows(records)
    payload = base64.b64encode(gzip.compress(buf.getvalue().encode("utf8"), mtime=0)).decode(
        "ascii"
    )
    chunks = [payload[i : i + 12000] for i in range(0, len(payload), 12000)]
    convert = {TEXT: "type text", CASH: "Currency.Type", INT: "Int64.Type", "double": "type number"}
    conversion = ", ".join('{"' + k + '", ' + convert[t] + "}" for k, t in columns)
    return [
        "let",
        "    Encoded = Text.Combine({",
        *[
            '        "' + piece + '"' + ("," if i + 1 < len(chunks) else "")
            for i, piece in enumerate(chunks)
        ],
        "    }),",
        "    Data = Binary.Decompress(Binary.FromText(Encoded, BinaryEncoding.Base64), Compression.GZip),",
        '    Source = Csv.Document(Data, [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        "    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),",
        "    Typed = Table.TransformColumnTypes(Headers, {" + conversion + '}, "en-US")',
        "in",
        "    Typed",
    ]


def table(name, description, columns, rows, *, hidden=(), sort=None):
    fields = []
    for col, kind in columns:
        f = {
            "name": col,
            "dataType": kind,
            "sourceColumn": col,
            "lineageTag": tag(name + "/" + col),
            "summarizeBy": "none",
        }
        if col in hidden:
            f["isHidden"] = True
        if sort and col in sort:
            f["sortByColumn"] = sort[col]
        fields.append(f)
    return {
        "name": name,
        "description": description,
        "lineageTag": tag(name),
        "columns": fields,
        "partitions": [
            {
                "name": name,
                "mode": "import",
                "source": {"type": "m", "expression": m_query(columns, rows)},
            }
        ],
    }


def read(name):
    with (HERE.parent / "analysis" / f"{name}.csv").open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def calendar_fields(value):
    return [value, value[:4], "Q" + str((int(value[-2:]) - 1) // 3 + 1)]


def add(t, name, dax, fmt, note):
    t.setdefault("measures", []).append(
        dict(
            name=name,
            expression=dax,
            formatString=fmt,
            description=note,
            lineageTag=tag("Measure/" + name),
        )
    )


def build():
    sales = table(
        "Sales",
        "Monthly billings by transaction market.",
        [
            ("Month", TEXT),
            ("Year", TEXT),
            ("Quarter", TEXT),
            ("Market", TEXT),
            ("Bills", INT),
            ("Gross pence", INT),
            ("Credit pence", INT),
        ],
        [
            calendar_fields(x["month"])
            + [x[k] for k in ("market", "purchases", "gross_pence", "credits_pence")]
            for x in read("monthly")
        ],
        hidden=["Bills", "Gross pence", "Credit pence"],
    )
    add(sales, "Orders", "SUM('Sales'[Bills])", NUMBER, "Positive merchandise invoices.")
    add(sales, "Gross sales", "SUM('Sales'[Gross pence]) / 100", GBP, "Sales before credits.")
    add(
        sales,
        "Credits",
        "SUM('Sales'[Credit pence]) / 100",
        GBP,
        "Absolute value of credit lines by posting date.",
    )
    add(sales, "Net sales", "[Gross sales] - [Credits]", GBP, "Merchandise sales after credits.")
    add(
        sales,
        "Credit share",
        "DIVIDE([Credits],[Gross sales])",
        PERCENT,
        "Credit value divided by gross sales.",
    )
    add(
        sales,
        "Avg order",
        "DIVIDE([Gross sales],[Orders])",
        GBP,
        "Gross sales per purchase invoice.",
    )

    cohorts = table(
        "Cohorts",
        "One row per observable cohort, first market and age in months.",
        [
            ("Cohort", TEXT),
            ("Start year", TEXT),
            ("Start quarter", TEXT),
            ("Market", TEXT),
            ("Age", INT),
            ("Base", INT),
            ("Active", INT),
        ],
        [
            calendar_fields(x["cohort"]) + [x[k] for k in ("market", "age", "base", "active")]
            for x in read("cohorts")
        ],
        hidden=["Base", "Active"],
    )
    add(
        cohorts,
        "Cohort size",
        "CALCULATE(SUM('Cohorts'[Base]), 'Cohorts'[Age]=0)",
        NUMBER,
        "Distinct first-observed customers.",
    )
    add(
        cohorts,
        "Retention",
        "DIVIDE(SUM('Cohorts'[Active]),SUM('Cohorts'[Base]))",
        PERCENT,
        "Active share at a given cohort age. Weighted by observable cohort sizes.",
    )
    for age in (1, 3, 6, 9, 12):
        add(
            cohorts,
            f"Month {age}",
            f"CALCULATE([Retention], 'Cohorts'[Age]={age})",
            PERCENT,
            f"Share buying again in month {age}. Unobserved cells are excluded.",
        )

    fields = [
        ("Account", TEXT),
        ("Market", TEXT),
        ("Segment", TEXT),
        ("Priority", TEXT),
        ("Recency band", TEXT),
        ("Risk band", TEXT),
        ("Score", "double"),
        ("Inactive flag", INT),
        ("Prior pence", INT),
        ("Future pence", INT),
    ]
    keys = "customer market segment priority recency_band risk_band risk inactive spend next_spend".split()
    buyers = table(
        "Buyers",
        "September 2011 evaluation snapshot. One row per eligible buyer.",
        fields,
        [[x[k] for k in keys] for x in read("customers")],
        hidden=[x[0] for x in fields[6:]],
    )
    add(buyers, "Buyers scored", "COUNTROWS('Buyers')", NUMBER, "One row per eligible buyer.")
    add(
        buyers,
        "Inactive",
        "SUM('Buyers'[Inactive flag])",
        NUMBER,
        "No qualifying order in the next 90 days.",
    )
    add(
        buyers,
        "Inactivity rate",
        "DIVIDE([Inactive],[Buyers scored])",
        PERCENT,
        "Observed 90-day inactivity.",
    )
    add(
        buyers,
        "Mean risk",
        "AVERAGE('Buyers'[Score])",
        PERCENT,
        "Average estimated inactivity probability.",
    )
    add(
        buyers,
        "Prior spend",
        "SUM('Buyers'[Prior pence]) / 100",
        GBP,
        "Gross sales in the previous 180 days.",
    )
    add(
        buyers,
        "Inactive spend",
        "CALCULATE([Prior spend], 'Buyers'[Inactive flag]=1)",
        GBP,
        "Past 180-day gross purchases by accounts subsequently inactive. No claim of losses or savings.",
    )
    add(
        buyers,
        "Next spend",
        "SUM('Buyers'[Future pence]) / 100",
        GBP,
        "Observed gross sales in next 90 days.",
    )
    tables = [sales, cohorts, buyers]
    model = {
        "name": "Retention",
        "compatibilityLevel": 1600,
        "model": {
            "culture": "en-US",
            "defaultPowerBIDataSourceVersion": "powerBI_V3",
            "sourceQueryCulture": "en-US",
            "dataAccessOptions": {"legacyRedirects": True, "returnErrorValuesAsNull": True},
            "tables": tables,
            "relationships": [],
            "annotations": [
                {"name": "PBI_QueryOrder", "value": json.dumps([t["name"] for t in tables])},
                {"name": "__PBI_TimeIntelligenceEnabled", "value": "0"},
            ],
        },
    }
    MODEL.mkdir(exist_ok=True)
    (MODEL / "model.bim").write_text(json.dumps(model, indent=2) + "\n", encoding="utf8")
    print(
        "Embedded", len(tables), "tables and", sum(len(t["measures"]) for t in tables), "measures."
    )


if __name__ == "__main__":
    build()
