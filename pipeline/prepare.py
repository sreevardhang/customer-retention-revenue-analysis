"""Convert the unmodified UCI zip into a small, auditable invoice extract."""

import csv
import hashlib
import json
import re
import sys
import tempfile
import urllib.request
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
SHA256 = "bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980"


def number(value):
    return str(int(value)) if isinstance(value, float) else str(value).strip()


def aggregate(source):
    from python_calamine import CalamineWorkbook

    with ZipFile(source) as archive:
        body = archive.read("online_retail_II.xlsx")
    if hashlib.sha256(body).hexdigest() != SHA256:
        raise ValueError("The workbook changed. Check the schema and cutoffs before rebuilding.")
    counts = Counter()
    accounts = {}
    bills = defaultdict(lambda: [0, 0, 0])
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "retail.xlsx"
        path.write_bytes(body)
        book = CalamineWorkbook.from_path(str(path))
        for index, name in enumerate(book.sheet_names):
            rows = book.get_sheet_by_name(name).iter_rows()
            assert next(rows) == [
                "Invoice",
                "StockCode",
                "Description",
                "Quantity",
                "InvoiceDate",
                "Price",
                "Customer ID",
                "Country",
            ]
            for invoice, sku, _, qty, time, price, buyer, country in rows:
                counts["source_lines"] += 1
                day = time.date().isoformat()
                # The workbook repeats Dec 1–9 2010. Use the later sheet for that whole month.
                if index == 0 and day >= "2010-12-01":
                    counts["overlapping_sheet"] += 1
                    continue
                if day >= "2011-12-01":
                    counts["partial_december"] += 1
                    continue
                if not buyer:
                    counts["no_customer"] += 1
                    continue
                # Numeric-leading product codes retain merchandise variants. Exclude fees, postage, etc.
                if not re.match(r"^[0-9]", number(sku)):
                    counts["non_product_code"] += 1
                    continue
                if price <= 0 or not qty:
                    counts["nonpositive_price_or_zero_units"] += 1
                    continue
                key = number(buyer)
                alias = accounts.setdefault(key, f"C{len(accounts) + 1:05d}")
                invoice = number(invoice)
                market = "UK" if country == "United Kingdom" else "International"
                amount = (abs(int(qty)) * Decimal(str(price)) * 100).quantize(
                    1, rounding=ROUND_HALF_UP
                )
                refund = int(qty < 0 or invoice.upper().startswith("C"))
                rec = bills[alias, invoice, day, market]
                rec[refund] += int(amount)
                rec[2] += 1
                counts["credit_lines" if refund else "sales_lines"] += 1
        book.close()
    assert counts["source_lines"] == 1067371 == sum(counts.values()) - counts["source_lines"]
    assert len({(c, n) for c, n, d, m in bills}) == len(bills)
    data = ROOT / "data"
    data.mkdir(exist_ok=True)
    with (data / "invoices.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            ["customer", "invoice", "day", "market", "gross_pence", "credits_pence", "lines"]
        )
        for i, ((buyer, _, day, market), rec) in enumerate(sorted(bills.items()), 1):
            writer.writerow([buyer, i, day, market, *rec])
    audit = dict(sorted(counts.items()))
    audit.update(invoices=len(bills), accounts=len(accounts), workbook_sha256=SHA256)
    (data / "audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf8")
    print(audit)


if __name__ == "__main__":
    if sys.argv[1:]:
        aggregate(Path(sys.argv[1]))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "uci.zip"
            urllib.request.urlretrieve(URL, path)
            aggregate(path)
