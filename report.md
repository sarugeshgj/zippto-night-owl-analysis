# Zippto Night Owl | Decision report

**Scope:** 340,249 raw order rows over 16 weeks; post-launch means 2026-09-28 onward (eight weeks in this file). Night is 00:00–03:59 IST. All results use cleaned, delivered, non-test orders.

## Executive read

Night delivery creates incremental demand under the free-delivery treatment, and its on-time rate beats day orders. It is still **not economically sustainable at current scale and costs**: fully loaded night contribution is **−₹191.48/order**, against **+₹94.69/day**. Keep service available for now, but stop blanket free delivery and test denser, targeted operations. The one-page decision memo is in [`memo.md`](memo.md); the 12 answers with query expressions are in [`answers.md`](answers.md).

## Data quality (M1)

| Issue | Before | Fix / removed | After |
|---|---:|---|---:|
| Duplicate order rows | 340,249 | 3,702 repeated `order_id` rows removed; keep first | 336,547 unique IDs |
| Mixed timestamps | 102,224 terminal-Z UTC rows; remaining app timestamps are IST wall time | Convert UTC rows by +05:30 before deriving hour/date | 0 UTC rows in analysis; 0 unparseable timestamps |
| City spellings | 102,359 rows use aliases/case/space variants across 4 cities | Map Bangalore/BLR→Bengaluru; Bombay→Mumbai; Gurgaon→Gurugram; Hyd→Hyderabad; trim/case normalize | 4 canonical cities |
| Test orders | 917 raw; 900 after duplicate removal | Exclude all test rows; 870 were otherwise delivered | 316,981 clean delivered orders |
| Refunds as negative rows | 10,128 raw; 10,005 after dedup | Keep separate from delivered order base; strip `-R`, link to base ID, use absolute negative GMV | 10,005/10,005 linked; ₹3,374,553.45 refunded GMV all-period |
| Non-delivered statuses | After dedup: 8,691 cancelled, 10,005 refunded, 317,851 delivered (870 test) | Retain delivered, non-test only | 316,981 delivered |

Alias count is the number of raw rows whose city label required normalization. The `Z` suffix is the row-level timestamp marker used for UTC conversion; the source-system field corroborates that those rows came from `legacy_pos`.

## Unit economics (M2)

Formula: **net revenue = 22% × (GMV − linked refunds − discount) + delivery fee**. Contribution subtracts rider cost by IST hour, ₹7 packaging per order, and fixed night-store costs. For the launch period, **16 night-enabled stores × 57 calendar nights × ₹2,300 = ₹2,097,600**. For each active store-night, that store’s ₹2,300 cost is divided across that store-night’s orders. The data has 895 active and 17 empty store-nights out of 912; the ₹39,100 empty-night cost is spread across that city’s night orders so the complete fixed-cost ledger is included.

| Band | Orders | GMV | Net revenue | Rider | Packaging | Store costs | Contribution | Contribution / order |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Day | 43,418 | ₹24,977,263 | ₹5,927,157 | ₹1,511,836 | ₹303,926 | ₹0 | ₹4,111,395 | **₹94.69** |
| Night | 8,835 | ₹4,189,354 | ₹980,127 | ₹512,430 | ₹61,845 | ₹2,097,600 | −₹1,691,748 | **−₹191.48** |

Night is margin-negative in every city. Hyderabad is worst (−₹288.76/order), then Gurugram (−₹282.52), Mumbai (−₹146.95), Bengaluru (−₹131.68).

## Experiment readout (M4)

Unit of assignment/analysis: customer, 42,000 assigned users, groups kept as assigned (intention-to-treat). City mix is balanced (χ²(3)=2.41, p=0.49); mean pre-launch orders are 1.023 treatment vs 1.028 control (p=0.67). CIs below are 95% customer-level bootstrap percentile intervals; p-values use Welch tests. Treatment/control denominators are assigned users unless marked purchaser-only.

| Outcome | Free delivery | Control | Difference | 95% CI | p |
|---|---:|---:|---:|---:|---:|
| Converted (≥1 order) | 62.49% | 62.37% | +0.13 pp | −0.81 to +1.07 pp | 0.788 |
| Orders per assigned user | 1.2660 | 1.2220 | +0.0440 | +0.0168 to +0.0702 | 0.0012 |
| Night orders per assigned user | 0.2237 | 0.1969 | +0.02685 | +0.01551 to +0.03882 | <0.001 |
| AOV among purchasers (descriptive) | ₹562.01 | ₹558.52 | +₹3.49 | −₹1.93 to +₹8.63 | 0.202 |
| Contribution / order among purchasers (descriptive) | ₹48.78 | ₹54.10 | −₹5.33 | −₹7.96 to −₹2.72 | <0.001 |
| Contribution per assigned user (fully loaded ITT) | ₹53.69 | ₹61.57 | −₹7.88 | −₹11.57 to −₹4.28 | <0.001 |

**Novelty check:** night orders/user lift is +44.9% week 1, +27.9% week 2, then +5.8%, +16.0%, +13.1%, +8.0%, +8.2%, and −11.0% in weeks 3–8. The late-period pattern suggests early novelty fades; week estimates are noisy, and no pre-registered week interaction is available. See the dashboard for week detail.

## AI judgment (M7)

AI helped draft the cleaning and analysis workflow, the dashboard structure, and a first pass at the report. I checked every reported KPI against the generated row-level aggregates and cost ledger, verified UTC rows from their `Z` suffix, and reconciled the 10,005 retained refund rows to base orders. One early calculation was wrong: it applied goods margin to pre-refund GMV. I corrected net revenue to use GMV less linked refunds and discounts, then reran the analysis; this lowered night contribution by ₹2.71/order. That check is why the refund and margin definitions are explicit above.

## Dashboard (M5)

The live dashboard is published at [Zippto Night Owl dashboard](https://sarugeshgj.github.io/zippto-night-owl-analysis/). It filters by city, hour band, week, and experiment group and includes order-level drill-down. The source Streamlit app is also in `dashboard/app.py`.

## Reproducibility

[`analysis.py`](analysis.py) performs timestamp conversion, cleaning, refund linking, cost allocation, statistical estimates and outputs. [`queries.sql`](queries.sql) provides the SQL answer queries. See [`README.md`](README.md) for setup.



## Bonus checks

Night customers placed **1.05 daytime orders per night customer** in the launch window, compared with **1.82 daytime orders per other ordering customer**. This is a raw customer-cohort comparison, not causal evidence that night delivery reduces day use; customer mix and ordering propensity differ.

A straight-line projection of the eight weekly night-order counts estimates **1,017, 998, 979 and 959 orders** in weeks 9–12 (95% prediction intervals **902–1,133**, **875–1,122**, **846–1,112**, **817–1,102**). It is a deliberately simple baseline, not a seasonal model; intervals are wide and uncertainty increases farther out. Use it for staffing ranges, not as a precise target.
