# Zippto Night Owl: answers

All monetary values are INR. Cleaned orders are delivered, non-test, deduplicated orders with timestamps converted to IST. The date cutoff is 2026-09-28 00:00 IST. Refund rows are linked by base `order_id`; their absolute value is deducted from GMV. Query names refer to runnable SQL in [`queries.sql`](queries.sql).

| # | Answer | Query used |
|---|---|---|
| 1 | **316,981 delivered orders** across all 16 weeks. | `Q1: SELECT COUNT(*) FROM clean_orders;` |
| 2 | Net GMV since launch: **Bengaluru ₹9,607,726.07**; **Mumbai ₹8,717,216.88**; **Hyderabad ₹5,141,723.08**; **Gurugram ₹5,109,722.41**. | `Q2: SELECT city, SUM(gmv-refund_gmv) ... GROUP BY city ORDER BY 2 DESC;` |
| 3 | **16.91%** night share (8,835 / 52,253 orders). | `Q3: SUM(hour<4)/COUNT(*)` |
| 4 | Mean GMV AOV: **night ₹474.18**, **day ₹575.27**. | `Q4: AVG(gmv) GROUP BY hour_band` |
| 5 | On-time: **night 79.67%**, **day 66.99%**. | `Q5: AVG(delivered_minutes <= promised_minutes) GROUP BY hour_band` |
| 6 | Contribution/order: **night −₹191.48**, **day +₹94.69**. Night contribution includes **₹2,097,600** in store-night costs (16 enabled stores × 57 calendar nights, including empty store-nights). | `Q6: SUM(net_revenue-rider-packaging-store_cost)/COUNT(*) GROUP BY hour_band` |
| 7 | **Hyderabad**, at **−₹288.76 per night order**. | `Q7: Q6 grouped by city, filtered to Night, ORDER BY contribution_per_order ASC LIMIT 1` |
| 8 | **39.53%** of customers with ≥1 night order repeated (≥2 night orders). | `Q8: night customer counts; AVG(order_count>=2)` |
| 9 | Refund rate: **night 2.60%**, **day 1.93%** (refunded GMV / GMV). | `Q9: SUM(refund_gmv)/SUM(gmv) GROUP BY hour_band` |
| 10 | **3,702 duplicate order rows removed** (keep first row per `order_id`). | `Q10: COUNT(*) - COUNT(DISTINCT order_id) FROM raw_orders` |
| 11 | **102,224 raw rows** have terminal `Z` UTC timestamps; each was converted to IST (+05:30). | `Q11: COUNT(*) WHERE created_at LIKE '%Z'` |
| 12 | Night orders per assigned user: **free delivery 0.2237**, **control 0.1969**, **+13.64% lift**. | `Q12: SUM(night orders)/assigned users by group; (free/control)-1` |

**Definitions / interpretation.** Refund rate uses GMV as a positive denominator and the absolute value of linked negative refund rows as numerator. Net revenue for contribution is `22% × (GMV − refunds − discount) + delivery fee`. Rider cost is matched by IST order hour; packaging is ₹7/order. Each ₹2,300 store-night cost is divided across that same store-night’s orders; empty store-nights remain in the city and total fixed-cost ledger (17 empty store-nights, ₹39,100). AOV is gross GMV/order, matching the question wording.
