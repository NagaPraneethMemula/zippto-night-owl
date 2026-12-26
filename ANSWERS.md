# Answer table

Queries run on the tables built by `sql/01_clean.sql`. Run `python run.py` to reproduce.

| # | Question | Answer |
|---|---|---|
| Q1 | Delivered orders after cleaning (all 16 weeks) | 316,981 |
| Q2 | Net GMV (GMV minus refunds) by city since launch, ranked | 1. Bengaluru ₹32,123,771.74 · 2. Mumbai ₹29,164,027.49 · 3. Gurugram ₹17,017,372.66 · 4. Hyderabad ₹16,815,852.52 |
| Q3 | Night share of orders since launch (%) | 16.89% |
| Q4 | AOV (GMV) night vs day since launch | Night ₹475.08 · Day ₹575.30 |
| Q5 | On-time % night vs day since launch | Night 80.31% · Day 66.58% |
| Q6 | Contribution margin per order night vs day since launch | Night −₹21.52 · Day ₹97.17 |
| Q7 | City with the most negative contribution margin per night order | Hyderabad (−₹52.14 per night order) |
| Q8 | Night repeat rate | 85.72% |
| Q9 | Refund rate (refunded GMV / GMV) night vs day since launch | Night 2.72% · Day 1.81% |
| Q10 | Duplicate order rows removed | 3,702 |
| Q11 | Raw rows stamped in UTC | 102,224 |
| Q12 | Night orders per assigned user since launch, by experiment group, and lift | Free delivery 0.7467 · Control 0.6501 · Lift +14.85% |

## Q1. Delivered orders after cleaning (all 16 weeks)

**Answer:** 316,981

```sql
SELECT count(*) AS delivered_orders FROM orders_clean;
```

## Q2. Net GMV (GMV minus refunds) by city since launch, ranked

**Answer:** 1. Bengaluru ₹32,123,771.74 · 2. Mumbai ₹29,164,027.49 · 3. Gurugram ₹17,017,372.66 · 4. Hyderabad ₹16,815,852.52

```sql
SELECT rank() OVER (ORDER BY sum(gmv - refund_amt) DESC) AS rnk, city,
       round(sum(gmv - refund_amt), 2) AS net_gmv_inr
FROM orders_clean WHERE since_launch GROUP BY city ORDER BY rnk;
```

## Q3. Night share of orders since launch (%)

**Answer:** 16.89%

```sql
SELECT round(100.0 * count(*) FILTER (is_night) / count(*), 2) AS night_share_pct
FROM orders_clean WHERE since_launch;
```

## Q4. AOV (GMV) night vs day since launch

**Answer:** Night ₹475.08 · Day ₹575.30

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band, round(avg(gmv), 2) AS aov_inr
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q5. On-time % night vs day since launch

**Answer:** Night 80.31% · Day 66.58%

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band,
       round(100.0 * avg(on_time::INT), 2) AS on_time_pct
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q6. Contribution margin per order night vs day since launch

**Answer:** Night −₹21.52 · Day ₹97.17

```sql
-- Night includes the full cost of all 16 night stores x all nights, orders or not.
WITH v AS (
  SELECT is_night, count(*) AS n, sum(net_revenue - rider_cost - packaging_cost) AS var_margin
  FROM orders_clean WHERE since_launch GROUP BY 1
), s AS (SELECT sum(store_cost) AS store_cost FROM store_nights)
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band,
       round((var_margin - CASE WHEN is_night THEN store_cost ELSE 0 END) / n, 2) AS cm_per_order_inr
FROM v CROSS JOIN s ORDER BY 1 DESC;
```

## Q7. City with the most negative contribution margin per night order

**Answer:** Hyderabad (−₹52.14 per night order)

```sql
WITH v AS (
  SELECT city, count(*) AS n, sum(net_revenue - rider_cost - packaging_cost) AS var_margin
  FROM orders_clean WHERE since_launch AND is_night GROUP BY 1
), s AS (SELECT city, sum(store_cost) AS store_cost FROM store_nights GROUP BY 1)
SELECT city, round((var_margin - store_cost) / n, 2) AS night_cm_per_order_inr
FROM v JOIN s USING (city) ORDER BY 2;
```

## Q8. Night repeat rate

**Answer:** 85.72%

```sql
WITH c AS (
  SELECT customer_id, count(*) AS n FROM orders_clean WHERE since_launch AND is_night GROUP BY 1
)
SELECT count(*) AS night_customers, count(*) FILTER (n >= 2) AS repeaters,
       round(100.0 * count(*) FILTER (n >= 2) / count(*), 2) AS repeat_rate_pct
FROM c;
```

## Q9. Refund rate (refunded GMV / GMV) night vs day since launch

**Answer:** Night 2.72% · Day 1.81%

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band,
       round(100.0 * sum(refund_amt) / sum(gmv), 2) AS refund_rate_pct
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q10. Duplicate order rows removed

**Answer:** 3,702

```sql
SELECT (SELECT count(*) FROM typed) - (SELECT count(*) FROM deduped) AS duplicate_rows_removed;
```

## Q11. Raw rows stamped in UTC

**Answer:** 102,224

```sql
SELECT count(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';
```

## Q12. Night orders per assigned user since launch, by experiment group, and lift

**Answer:** Free delivery 0.7467 · Control 0.6501 · Lift +14.85%

```sql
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
```
