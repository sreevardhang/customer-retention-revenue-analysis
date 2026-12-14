# Data dictionary and reconciliation

## Source

Daqing Chen (2012), [Online Retail II](https://doi.org/10.24432/C5CG6D), UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Workbook download](https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip). The original data covers a UK online retailer selling gift merchandise, including to wholesalers. The original workbook is excluded from the repository. [prepare.py](../pipeline/prepare.py) downloads or reads the ZIP, verifies the SHA-256 of the XLSX and applies the following rules in order.

| Operation | Lines excluded | Lines remaining |
|---|---:|---:|
| Source across both worksheets | — | 1,067,371 |
| Drop 1–9 Dec 2010 from the first sheet, keeping the second sheet for that month | 22,523 | 1,044,848 |
| Exclude incomplete Dec 2011 | 25,526 | 1,019,322 |
| Require a customer ID | 227,423 | 791,899 |
| Require a stock code starting with a digit | 3,600 | 788,299 |
| Require a positive price and nonzero quantity | 60 | 788,239 |

The stock code rule excludes postage, fees and manual adjustments. It is a proxy for merchandise and can omit atypical products. Identical lines within an invoice are retained because there is no line identifier to distinguish repeated units from duplicates. The revenue totals describe identified accounts under these rules. Missing customer IDs can bias the findings toward known buyers.

## Invoice extract

`invoices.csv` contains 42,964 distinct invoice or credit records. The input has 770,945 sales lines and 17,294 credit lines. Negative quantities or invoice codes starting with C count as credits. Each line is valued in GBP, rounded half up to the nearest penny, and aggregated. Credits count when posted and may relate to earlier sales. The workbook has no reliable order-level return linkage.

| Field | Meaning |
|---|---|
| `customer`, `invoice` | Local customer code and invoice key replacing the original identifiers. The mapping is omitted. |
| `day`, `market` | Invoice date and UK or International grouping. |
| `gross_pence`, `credits_pence` | Positive sales and absolute credits in integer pence. Net equals gross less credits. |
| `lines` | Source lines represented by the invoice. |

5,847 accounts have postings. Of these, 5,824 have a purchase and 23 have only credits. The latter affect net sales but never enter the buyer cohorts. [audit.json](audit.json) stores the source hash and exclusion counts.

## Monthly and cohort tables

- [Monthly](../analysis/monthly.csv) has one row per calendar month and market. Orders count positive invoices. Average order value divides gross sales by orders. Credit share divides credits by gross sales. Customer counts are distinct within a cell and cannot be summed across months.
- [Cohorts](../analysis/cohorts.csv) has one row per first observed month, first market and observed month of age. Month 0 is the first purchase in the dataset. A customer may have ordered before the observation window. Month N retention equals buyers who purchased in month N divided by the observable cohort size. At each age, sum active buyers and eligible cohort sizes separately before dividing. Missing future months remain absent. This is a point-in-time rate, so it can rise.
- The revenue page uses invoice market, the cohort page uses first purchase market and the model uses most recent purchase market in the history window.

## September buyer snapshot

[customers.csv](../analysis/customers.csv) is one row per eligible buyer at the beginning of 1 September 2011. The feature period is 5 March through 31 August inclusive. The outcome period is 1 September through 29 November inclusive.

| Field | Meaning |
|---|---|
| `recency`, `orders`, `spend` | Days since last purchase, number of positive invoices, gross spend in pence over the prior 180 days. |
| `credits`, `oldest`, `months_active` | Credits in pence, days since earliest purchase in the window and distinct calendar months with a purchase. |
| `spend_90`, `orders_30` | Gross spend in pence over 90 days and purchases in 30 days. |
| `inactive`, `next_spend` | Observed target and subsequent gross spend in pence. Used only for evaluation. |
| `risk`, `risk_band`, `recency_band` | Selected model probability, 20-point probability interval and 30-day age interval. |
| `exposure`, `pool` | Rounded product of score and historical spend in pence, and membership in the highest-scoring half. This heuristic is used only for ranking. |
| `*_rank`, `priority` | Global rank under each policy with customer code breaking ties. Priority flags the top 250 balanced ranks. The browser filters global ranks to the selected market before applying its own limit. |

### RFM segments

Recency, frequency and monetary value refer to the same prior 180 days. The following rules apply in order.

| Segment | Rule |
|---|---|
| Recent single | One invoice, last purchase within 60 days |
| Lapsed single | One invoice, last purchase more than 60 days ago |
| Lapsed repeat | Multiple invoices, last purchase more than 60 days ago |
| Core | At least four invoices, at least £1,000 gross and last purchase within 60 days |
| Active repeat | Remaining repeat buyers |

The cutoffs illustrate business rules. Lapsed describes past recency. The separate 90-day outcome describes future inactivity.

### Model features

The ten inputs are recency, log order count, log spend, log average basket, credit-to-sales ratio capped at one, recent order count, trailing 90-day share of spend, months active, days between earliest and latest purchases, and UK market indicator. Monetary features use pounds before `log1p`. The logistic model fits its scaler on training rows only. The forest uses 220 trees with maximum depth 9, a 40-row minimum leaf and seed 174.

