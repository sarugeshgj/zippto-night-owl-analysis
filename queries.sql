-- Zippto Night Owl answer queries (SQLite-style SQL).
-- The reproducible cleaning script materializes clean_orders and order_refunds.
-- clean_orders has one delivered non-test row per order_id and IST created_at_ist.
-- It includes since_launch, band, refund_gmv, and contribution (after full cost allocation).
-- For Q10/Q11, load raw_orders from the provided raw CSV.

-- Q1: all-period cleaned delivered count
SELECT COUNT(*) AS delivered_orders FROM clean_orders;

-- Q2: net GMV by city since launch, ranked
SELECT city_clean AS city, ROUND(SUM(gmv - refund_gmv), 2) AS net_gmv
FROM clean_orders WHERE created_at_ist >= '2026-09-28 00:00:00'
GROUP BY city_clean ORDER BY net_gmv DESC;

-- Q3: night share since launch
SELECT 100.0 * SUM(CASE WHEN CAST(strftime('%H', created_at_ist) AS INTEGER) < 4 THEN 1 ELSE 0 END)/COUNT(*) AS night_share_pct
FROM clean_orders WHERE created_at_ist >= '2026-09-28 00:00:00';

-- Q4: gross GMV AOV by band since launch
SELECT CASE WHEN CAST(strftime('%H', created_at_ist) AS INTEGER) < 4 THEN 'Night' ELSE 'Day' END AS hour_band,
       AVG(gmv) AS aov
FROM clean_orders WHERE created_at_ist >= '2026-09-28 00:00:00' GROUP BY 1;

-- Q5: on-time rate by band since launch
SELECT CASE WHEN CAST(strftime('%H', created_at_ist) AS INTEGER) < 4 THEN 'Night' ELSE 'Day' END AS hour_band,
       AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END) AS on_time_pct
FROM clean_orders WHERE created_at_ist >= '2026-09-28 00:00:00' GROUP BY 1;

-- Q6: contribution/order by hour band. `contribution` is created by analysis.py
-- after charging the full store-night ledger, including any zero-order store-nights.
SELECT band AS hour_band, SUM(contribution) AS contribution,
       AVG(contribution) AS contribution_per_order
FROM clean_orders WHERE created_at_ist >= '2026-09-28 00:00:00' GROUP BY band;

-- Q7: city with lowest night contribution/order
SELECT city_clean, AVG(contribution) AS contribution_per_night_order
FROM clean_orders WHERE created_at_ist >= '2026-09-28 00:00:00' AND band='Night'
GROUP BY city_clean ORDER BY contribution_per_night_order ASC LIMIT 1;

-- Q8: repeat rate among customers with at least one night order
WITH c AS (
 SELECT customer_id, COUNT(*) AS night_orders FROM clean_orders
 WHERE created_at_ist >= '2026-09-28 00:00:00' AND CAST(strftime('%H',created_at_ist) AS INTEGER)<4
 GROUP BY customer_id
)
SELECT 100.0*AVG(CASE WHEN night_orders>=2 THEN 1.0 ELSE 0.0 END) AS repeat_rate_pct FROM c;

-- Q9: refunded GMV as a share of GMV by band
SELECT CASE WHEN CAST(strftime('%H',o.created_at_ist) AS INTEGER)<4 THEN 'Night' ELSE 'Day' END AS hour_band,
       SUM(o.refund_gmv)/SUM(o.gmv) AS refund_rate
FROM clean_orders o WHERE o.created_at_ist >= '2026-09-28 00:00:00' GROUP BY 1;

-- Q10: duplicate raw rows removed (deduplicate on order_id, first row retained)
SELECT COUNT(*)-COUNT(DISTINCT order_id) AS duplicate_rows_removed FROM raw_orders;

-- Q11: terminal Z denotes UTC in the raw export
SELECT COUNT(*) AS raw_utc_rows FROM raw_orders WHERE created_at LIKE '%Z';

-- Q12: night orders per assigned user and lift, including users with zero night orders
WITH n AS (
 SELECT customer_id, COUNT(*) AS night_orders FROM clean_orders
 WHERE created_at_ist >= '2026-09-28 00:00:00' AND CAST(strftime('%H',created_at_ist) AS INTEGER)<4 GROUP BY customer_id
), g AS (
 SELECT a.experiment_group, AVG(COALESCE(n.night_orders,0.0)) AS night_orders_per_assigned_user
 FROM experiment_assignment a LEFT JOIN n ON n.customer_id=a.customer_id GROUP BY a.experiment_group
)
SELECT *, 100.0*(MAX(CASE WHEN experiment_group='free_delivery' THEN night_orders_per_assigned_user END) OVER () /
                  MAX(CASE WHEN experiment_group='control' THEN night_orders_per_assigned_user END) OVER ()-1) AS lift_pct
FROM g;

