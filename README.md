# Customer Retention & Revenue Analysis

**A retailer can contact 250 buyers. Should it start with the people most likely to lapse or the ones who previously spent the most?**

In a historical test, the risk model found **165 buyers who went inactive**. Ranking by spend alone found just **23**, but those 23 had spent **£146,308** in the previous 180 days. A list that balanced both objectives found **128** inactive buyers with **£91,135** in past purchases.

I would test the balanced list against a simple recency rule before paying for an incentive. Past spending helps size the opportunity. Only a controlled experiment can show whether outreach changes purchasing.

[Open the case study](analysis/README.md) · [Power BI file](powerbi/Retention.pbix) · [Interactive HTML](preview/index.html) · [SQL](sql) · [Python](pipeline/build.py) · [Data definitions](data/README.md)

![Power BI report showing the difference between predicted and observed inactivity and past spending by segment](docs/risk.png)

## Try it in two minutes

Download and extract the repository. Both reports include their data.

1. **Compare outreach lists** in `preview/index.html`. Open the file locally in a browser. Try 100, 250 and 500 contacts. Switch markets or export the current comparison to CSV. GitHub's file viewer displays the source code.
2. **Check the shortlist** in `powerbi/Retention.pbix`. On **Inactivity risk**, set **Priority** to **Top 250**. This is the balanced list. The cards should show 128 inactive buyers, 51.2% inactivity and £91,135 in prior spend.
3. **Inspect retention** on **Cohort retention**. Switch the start quarter or use the browser heatmap to see why young cohorts have fewer observable months.

## What the data shows

| Business question | Finding |
|---|---|
| How much business is represented? | 35,818 purchase invoices and £16.07 million in net merchandise sales across 24 complete months. |
| Do single-order customers behave differently? | Among September's eligible buyers, 56.0% of those with one order in the prior 180 days went inactive, versus 24.9% of repeat buyers. |
| Can we rank inactivity risk better than time since purchase? | Logistic regression achieved 0.733 ROC-AUC on a later period, versus 0.657 for recency alone. |
| Can we use the raw scores to forecast losses? | The mean score was 52.3% and observed inactivity was 39.3%. The scores need recalibration before use in forecasts. |

An inactive customer placed **no qualifying order in the next 90 days**. Retail customers may return after that window. The study measures a pause in purchasing and makes no assumption about permanent customer loss.

![Power BI sales report with net revenue, credit share and monthly purchase volume](docs/revenue.png)

## How the project works

- **Python** checks the source workbook, removes an overlap between worksheets and replaces source identifiers with local codes.
- **SQLite** builds monthly revenue, 24 first-purchase cohorts and customer snapshots using date ranges, window functions and conditional aggregation.
- **pandas and scikit-learn** compare logistic regression and random forest against recency. Training labels must be fully observed before each evaluation date.
- **Power BI** uses 20 DAX measures across three pages. The [editable source and refresh instructions](powerbi/README.md) are included.
- **The browser report** adds a cohort heatmap and a capacity comparison. It runs offline, with no server, external scripts or credentials.

## Reproduce the study

The repository includes a small [invoice extract](data/invoices.csv). Use Python 3.12 with SQLite 3.37 or newer. From the repository root, in a fresh Python environment, run the following.

```sh
python -m pip install -r requirements.txt
python pipeline/build.py
python preview/build.py
python powerbi/build_model.py
python -m unittest discover -s tests -v
```

The build writes `build/retail.sqlite` and the [analysis files](analysis/). The optional browser logic tests run with `node tests/preview.cjs` using Node.js 20 or newer. To start with the original workbook, run `python pipeline/prepare.py` before the commands following installation. Alternatively pass the downloaded ZIP path to the script. It verifies the workbook checksum before processing.

The saved PBIX is a snapshot. Changes to the data or DAX require a refresh and Save As in Desktop. See the [Power BI guide](powerbi/README.md).

## Data and attribution

Daqing Chen (2012), [Online Retail II](https://doi.org/10.24432/C5CG6D), UCI Machine Learning Repository. The [original dataset](https://archive.ics.uci.edu/dataset/502/online%2Bretail%2Bii) and these derived data are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [data notes](data/README.md) list filters, transformations and coverage limitations. The project uses historical records from a UK retailer. No employer data or campaign outcomes are included.

