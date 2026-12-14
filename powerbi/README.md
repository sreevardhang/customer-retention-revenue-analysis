# Power BI guide

Open [Retention.pbix](Retention.pbix) in Power BI Desktop. It is already populated and works offline. The [PBIP](Retention.pbip) and its two sibling folders contain the editable definitions.

| Page | Source and grain | Filters |
|---|---|---|
| Revenue | [Monthly](../analysis/monthly.csv) · 48 market-months | Market, year, quarter |
| Cohort retention | [Cohorts](../analysis/cohorts.csv) · 600 observed market, start month and age combinations | Market, start year, start quarter |
| Inactivity risk | [Customers](../analysis/customers.csv) · 2,768 buyers as of September 2011 | Market, segment, priority |

The three tables are deliberately separate. For example, joining a month of revenue to each cohort age would duplicate revenue. Each page uses one table with independent slicers. The priority filter refers to the balanced list generated before market filtering. Use the browser comparison for other list sizes.

## Measures

The [model builder](build_model.py) contains 20 DAX measures. The following examples show how cohort rates use observable buyers and how historical value is separated from subsequent inactivity.

```dax
Retention = DIVIDE(SUM('Cohorts'[Active]), SUM('Cohorts'[Base]))
Month 3 = CALCULATE([Retention], 'Cohorts'[Age] = 3)
Prior spend = SUM('Buyers'[Prior pence]) / 100
Inactive spend = CALCULATE([Prior spend], 'Buyers'[Inactive flag] = 1)
```

Checks with no filters applied should show £16,072,798 net sales, 5,824 buyers, 23.3% month-one retention, 2,768 scored buyers and 39.3% observed inactivity. Setting Priority to Top 250 should give 128 later inactive buyers with £91,135 in prior gross purchases.

## Refresh the source project

The Power Query partitions read gzip-compressed CSV snapshots directly from the model. No local path, connector or service login is required. The model and report builders overwrite generated definitions. Preserve any manual edits before rebuilding.

1. Close the report. Run the analysis from the repository root, then run `python powerbi/build_model.py`. The separate `python powerbi/build_report.py` command regenerates the report layout only.
2. Open `Retention.pbip` in Desktop and choose **Home → Refresh**. The project excludes the desktop cache. During verification, Desktop reported a cyclic reference on the initial load. Closing that message and choosing **Refresh now** again loaded all three independent tables.
3. Verify the results above. Use **Save As → Power BI file (.pbix)** to update the portable copy. Source changes alone leave the saved PBIX unchanged.

[Project overview](../README.md) · [Microsoft's Power BI project reference](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview)

