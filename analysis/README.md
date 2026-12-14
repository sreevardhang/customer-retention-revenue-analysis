# Retention decision brief

## Who should receive the first 250 contacts?

Test a list that combines purchase history with inactivity risk. A second list selected by days since purchase provides a cheap benchmark. The trade-off matters because customers most likely to stop ordering often have small baskets.

On 1 September 2011, 2,768 customers had purchased in the preceding 180 days. Of these, **1,088 (39.3%)** placed no order from 1 September through 29 November inclusive. They accounted for £615,853.34 of prior gross purchases.

| Selection rule | Later inactive | Precision | Lift vs. population | Prior gross spend of later inactive buyers |
|---|---:|---:|---:|---:|
| Highest inactivity score | 165 | 66.0% | 1.68× | £18,260 |
| Longest since last order | 156 | 62.4% | 1.59× | £48,049 |
| Balanced | 128 | 51.2% | 1.30× | £91,135 |
| Highest past spend | 23 | 9.2% | 0.23× | £146,308 |

Each rule selects 250 customers independently. Lists may overlap. **Balanced** takes the higher-risk half of all eligible customers, then prioritizes the largest product of prior spend and risk score. The threshold and contact limits are scenario assumptions. Historical value is descriptive. No campaign was run and no recovered revenue is attributed to the rankings.

Compared with recency, the balanced list covers about **1.90×** as much historical spend among later inactive buyers, while finding **28 fewer**. A team focused on reaching the greatest number of inactive buyers would choose the risk ranking instead. The [capacity analysis](strategies.csv) shows that at 100 contacts the risk and recency lists tie at 67 inactive customers each.

## Who stopped buying?

Among buyers with one order in the previous 180 days, 717 of 1,280 went inactive (56.0%). Among those with multiple orders, 371 of 1,488 went inactive (24.9%). The two groups differ in purchase frequency by construction. This descriptive comparison cannot establish whether inducing a second purchase improves retention.

The [five RFM segments](segments.csv) separate recent and lapsed buyers. The core group accounted for about £2.06 million of £3.49 million in past purchases. Only 27 of 435 core buyers went inactive. This is why a spend-only campaign would contact many customers who would have returned anyway.

![First observed cohorts and month-specific repeat purchase rates](../docs/cohorts.png)

The calendar analysis uses 5,824 distinct buyers across all 24 months. In month one, 1,315 of 5,633 observable buyers purchased again (23.3%). In month six, the rate was 1,088 of 4,908 (22.2%). Each denominator includes only customers with a complete follow-up month. The two 1,088 counts in this study are coincidental and describe different populations.

## How reliable is the model?

| Evaluation | Last training snapshot | Training rows | Scored buyers | Inactive |
|---|---|---:|---:|---:|
| Validation on 1 Jun 2011 | 1 Mar 2011 | 30,673 | 2,658 | 50.0% |
| Final test on 1 Sep 2011 | 1 Jun 2011 | 39,677 | 2,768 | 39.3% |

One training row is a customer at a monthly cutoff. The same buyer can appear over time, as in a recurring outreach program. At each cutoff the 180-day feature window ends before the 90-day outcome window begins. Training uses only snapshots whose full outcome windows have closed. Customer identifiers, dates and outcomes are excluded from the model inputs.

| Method | Validation ROC-AUC | September ROC-AUC | September average precision | Brier score |
|---|---:|---:|---:|---:|
| Recency | 0.6603 | 0.6571 | 0.5431 | — |
| Logistic regression | 0.7524 | 0.7330 | 0.5868 | 0.2184 |
| Random forest | 0.7520 | 0.7362 | 0.5963 | 0.2163 |

Logistic regression narrowly led on validation AUC. The September forest result is slightly higher. Keeping the validation choice prevents the test period from deciding which model to deploy. A paired 1,000-sample customer bootstrap puts the selected model's test AUC at **0.713–0.751** and its gain over recency at **0.059–0.092** (95% percentile intervals). These intervals condition on one fitted model and season. They cannot quantify future seasonal shifts.

**Calibration is the main limitation.** Inactivity fell between validation and testing. The model overpredicted it in every [score band](calibration.csv). The mean forecast exceeded the observed rate by 13.0 percentage points. Use scores for ordering accounts only. Before a live rollout, validate across additional seasons and recalibrate on a separate recent sample. The dataset spans just two years and includes wholesale customers.

## A test that could establish incremental value

1. Build the union of eligible lists and label overlap before assignment. Confirm contact eligibility and remove suppressed accounts.
2. Within each combination of list membership and market, randomize eligible customers between outreach and a no-contact control. Keep the offer and timing consistent.
3. Set sample size from a business-relevant effect and historical variability. A list of 250 is a planning example and may be too small to detect a modest effect.
4. Measure 90-day incremental contribution per eligible buyer after credits, product cost, discounts and contact costs. Repeat rate is a secondary measure. Track unsubscribes separately. Costs and response data would need to be collected.

[Model scores](models.csv) · [Uncertainty](intervals.csv) · [Customer rankings](customers.csv) · [Full definitions](../data/README.md)

