-- The 12 business questions. Each block starts with "-- Qn: title"; run.py executes them in order.

-- Q1: Delivered orders after cleaning (all 16 weeks)
SELECT count(*) AS delivered_orders FROM orders_clean;

-- Q2: Net GMV (GMV minus refunds) by city since launch, ranked
SELECT rank() OVER (ORDER BY sum(gmv - refund_amt) DESC) AS rnk, city,
       round(sum(gmv - refund_amt), 2) AS net_gmv_inr
FROM orders_clean WHERE since_launch GROUP BY city ORDER BY rnk;

-- Q3: Night share of orders since launch (%)
SELECT round(100.0 * count(*) FILTER (is_night) / count(*), 2) AS night_share_pct
FROM orders_clean WHERE since_launch;

-- Q4: AOV (GMV) night vs day since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band, round(avg(gmv), 2) AS aov_inr
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;

-- Q5: On-time % night vs day since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band,
       round(100.0 * avg(on_time::INT), 2) AS on_time_pct
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;

-- Q6: Contribution margin per order night vs day since launch
-- Night includes the full cost of all 16 night stores x all nights, orders or not.
WITH v AS (
  SELECT is_night, count(*) AS n, sum(net_revenue - rider_cost - packaging_cost) AS var_margin
  FROM orders_clean WHERE since_launch GROUP BY 1
), s AS (SELECT sum(store_cost) AS store_cost FROM store_nights)
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band,
       round((var_margin - CASE WHEN is_night THEN store_cost ELSE 0 END) / n, 2) AS cm_per_order_inr
FROM v CROSS JOIN s ORDER BY 1 DESC;

-- Q7: City with the most negative contribution margin per night order
WITH v AS (
  SELECT city, count(*) AS n, sum(net_revenue - rider_cost - packaging_cost) AS var_margin
  FROM orders_clean WHERE since_launch AND is_night GROUP BY 1
), s AS (SELECT city, sum(store_cost) AS store_cost FROM store_nights GROUP BY 1)
SELECT city, round((var_margin - store_cost) / n, 2) AS night_cm_per_order_inr
FROM v JOIN s USING (city) ORDER BY 2;

-- Q8: Night repeat rate
WITH c AS (
  SELECT customer_id, count(*) AS n FROM orders_clean WHERE since_launch AND is_night GROUP BY 1
)
SELECT count(*) AS night_customers, count(*) FILTER (n >= 2) AS repeaters,
       round(100.0 * count(*) FILTER (n >= 2) / count(*), 2) AS repeat_rate_pct
FROM c;

-- Q9: Refund rate (refunded GMV / GMV) night vs day since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band,
       round(100.0 * sum(refund_amt) / sum(gmv), 2) AS refund_rate_pct
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;

-- Q10: Duplicate order rows removed
SELECT (SELECT count(*) FROM typed) - (SELECT count(*) FROM deduped) AS duplicate_rows_removed;

-- Q11: Raw rows stamped in UTC
SELECT count(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';

-- Q12: Night orders per assigned user since launch, by experiment group, and lift
WITH u AS (
  SELECT e.experiment_group AS grp, count(DISTINCT e.customer_id) AS users, count(o.order_id) AS night_orders
  FROM experiment e
  LEFT JOIN orders_clean o ON o.customer_id = e.customer_id AND o.is_night AND o.since_launch
  GROUP BY 1
)
SELECT grp, users, night_orders, round(night_orders * 1.0 / users, 4) AS night_orders_per_user,
       round(100 * ((night_orders * 1.0 / users)
             / max(night_orders * 1.0 / users) FILTER (grp = 'control') OVER () - 1), 2) AS lift_vs_control_pct
FROM u ORDER BY grp DESC;
