-- Zippto Night Owl: cleaning. Run from the repo root (see run.py). DuckDB.
CREATE OR REPLACE TABLE raw_orders AS
SELECT * FROM read_csv('raw/orders.csv', header=true, all_varchar=true);
CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('raw/stores.csv', header=true);
CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv('raw/customers.csv', header=true);
CREATE OR REPLACE TABLE experiment AS SELECT * FROM read_csv('raw/experiment_assignment.csv', header=true);
CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv('raw/cost_rider_by_hour.csv', header=true);

-- Step 1: types, IST timestamps (legacy_pos rows end in 'Z' = UTC, +5:30), one city spelling.
CREATE OR REPLACE TABLE typed AS
SELECT order_id,
       regexp_replace(order_id, '-R$', '') AS base_order_id,
       customer_id, store_id, rider_id,
       CASE lower(trim(city))
            WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
            WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
            WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
            WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad' END AS city,
       CASE WHEN created_at LIKE '%Z'
            THEN strptime(created_at, '%Y-%m-%dT%H:%M:%SZ') + INTERVAL 330 MINUTE
            ELSE strptime(created_at, '%Y-%m-%d %H:%M:%S') END AS ts_ist,
       source_system, status,
       gmv::DOUBLE AS gmv, discount::DOUBLE AS discount, delivery_fee::DOUBLE AS delivery_fee,
       NULLIF(promo_code, '') AS promo_code,
       promised_minutes::INT AS promised_minutes,
       TRY_CAST(delivered_minutes AS DOUBLE) AS delivered_minutes,
       is_test = 'True' AS is_test
FROM raw_orders;

-- Step 2: drop duplicates. Copies of an order_id differ only in city spelling / clock, so
-- after step 1 they are identical (checked in data_quality).
CREATE OR REPLACE TABLE deduped AS
SELECT * FROM typed
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system) = 1;

-- Step 3: drop test orders (is_test flag; all are customer C_TEST_QA, T-prefixed, GMV 1.00).
CREATE OR REPLACE TABLE no_test AS SELECT * FROM deduped WHERE NOT is_test;

-- Step 4: delivered orders, with refunds (separate negative rows) attached to the original order,
-- so a refund is always reported in the period and night/day band of the order it belongs to.
CREATE OR REPLACE TABLE orders_clean AS
WITH ref AS (
  SELECT base_order_id, -sum(gmv) AS refund_amt FROM no_test WHERE status = 'REFUNDED' GROUP BY 1
)
SELECT d.order_id, d.customer_id, d.store_id, d.city, d.ts_ist,
       CAST(d.ts_ist AS DATE) AS order_date,
       hour(d.ts_ist) AS hour_ist,
       hour(d.ts_ist) < 4 AS is_night,
       d.ts_ist >= TIMESTAMP '2026-09-28 00:00:00' AS since_launch,
       1 + date_diff('day', DATE '2026-08-03', CAST(d.ts_ist AS DATE)) // 7 AS week_no,
       e.experiment_group,
       d.gmv, d.discount, d.delivery_fee, d.promo_code,
       d.promised_minutes, d.delivered_minutes,
       d.delivered_minutes <= d.promised_minutes AS on_time,
       coalesce(r.refund_amt, 0) AS refund_amt,
       0.22::DOUBLE * (d.gmv - d.discount) + d.delivery_fee AS net_revenue,   -- cost_sheet.json
       rc.rider_cost_per_order::DOUBLE AS rider_cost,
       7.0::DOUBLE AS packaging_cost
FROM no_test d
JOIN rider_cost rc ON rc.hour = hour(d.ts_ist)
LEFT JOIN ref r ON r.base_order_id = d.order_id
LEFT JOIN experiment e USING (customer_id)
WHERE d.status = 'DELIVERED';

-- Night store cost: every night-enabled store, every night since launch, orders or not.
CREATE OR REPLACE TABLE store_nights AS
SELECT s.store_id, s.city, CAST(n AS DATE) AS night_date, 2300.0::DOUBLE AS store_cost,
       count(o.order_id) AS orders
FROM stores s
CROSS JOIN generate_series(DATE '2026-09-28',
                           (SELECT max(order_date) FROM orders_clean), INTERVAL 1 DAY) t(n)
LEFT JOIN orders_clean o
       ON o.store_id = s.store_id AND o.is_night AND o.order_date = CAST(n AS DATE)
WHERE s.night_enabled
GROUP BY ALL;

-- Order-level margin with the store-night cost spread over that store-night's orders.
CREATE OR REPLACE TABLE order_margin AS
SELECT o.*,
       CASE WHEN o.is_night AND o.since_launch THEN sn.store_cost / sn.orders ELSE 0 END AS store_cost,
       o.net_revenue - o.rider_cost - o.packaging_cost
         - CASE WHEN o.is_night AND o.since_launch THEN sn.store_cost / sn.orders ELSE 0 END AS cm
FROM orders_clean o
LEFT JOIN store_nights sn ON sn.store_id = o.store_id AND sn.night_date = o.order_date;
