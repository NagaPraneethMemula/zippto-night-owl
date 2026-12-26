"""Run the whole analysis: python run.py  (expects the dataset CSVs in raw/)."""
import re, subprocess, sys
from pathlib import Path
import duckdb
import pandas as pd

Path('data').mkdir(exist_ok=True); Path('outputs').mkdir(exist_ok=True)
con = duckdb.connect()
con.execute(Path('sql/01_clean.sql').read_text())
q = lambda s: con.execute(s).df()

# ---- data-quality log ----
n = lambda s: con.execute(s).fetchone()[0]
rows = [
 ('Duplicate order rows (same order_id)', n('select count(*)-count(distinct order_id) from typed'), 'Keep one row per order_id'),
 ('...of which an exact-match check would find', n('select count(*)-(select count(*) from (select distinct * from raw_orders)) from raw_orders'), 'Why exact matching is not enough'),
 ('City spelled a non-standard way (raw rows)', n("select count(*) from raw_orders where city not in ('Bengaluru','Mumbai','Gurugram','Hyderabad')"), 'Trim, lower-case, map 13 spellings to 4'),
 ('Timestamps in UTC (legacy_pos rows)', n("select count(*) from raw_orders where created_at like '%Z'"), 'Add 5h30m to get IST'),
 ('UTC rows whose night/day label flips on conversion', n("select count(*) from typed where source_system='legacy_pos' and (hour(ts_ist)<4) != (hour(ts_ist - interval 330 minute)<4)"), 'Fixed by the IST conversion'),
 ('Test order rows (raw)', n('select count(*) from typed where is_test'), 'Removed (after dedup: %d)' % n('select count(*) from deduped where is_test')),
 ('Refund rows, negative GMV (raw)', n("select count(*) from typed where status='REFUNDED'"), 'Not orders: netted against the original order_id'),
 ('Cancelled rows (raw)', n("select count(*) from typed where status='CANCELLED'"), 'Excluded: never delivered'),
]
pd.DataFrame(rows, columns=['issue','rows_affected','fix']).to_csv('outputs/data_quality.csv', index=False)
funnel = [
 ('Raw rows', n('select count(*) from raw_orders')),
 ('After removing duplicates', n('select count(*) from deduped')),
 ('After removing test orders', n('select count(*) from no_test')),
 ('After removing refund rows', n("select count(*) from no_test where status<>'REFUNDED'")),
 ('Delivered orders (cancelled removed)', n('select count(*) from orders_clean')),
]
pd.DataFrame(funnel, columns=['step','rows']).to_csv('outputs/cleaning_funnel.csv', index=False)

# ---- integrity checks (fail loudly) ----
checks = {
 'duplicate copies disagree after cleaning': "select count(*) from (select order_id from typed group by 1 having count(distinct (customer_id,store_id,city,ts_ist,status,gmv,discount,delivery_fee,delivered_minutes))>1)",
 'unmapped city': "select count(*) from typed where city is null",
 'refund without delivered original': "select count(*) from no_test r where status='REFUNDED' and base_order_id not in (select order_id from orders_clean)",
 'refund larger than order': "select count(*) from orders_clean where refund_amt>gmv+0.01",
 'order city differs from store city': "select count(*) from orders_clean o join stores s using(store_id) where o.city<>s.city",
 'night order at a non-night store': "select count(*) from orders_clean o join stores s using(store_id) where is_night and since_launch and not night_enabled",
}
for name, sql in checks.items():
    bad = n(sql); print(f'check  {name}: {bad}'); assert bad == 0, name

# ---- 12 questions ----
blocks = re.split(r'^-- (Q\d+): (.*)$', Path('sql/02_questions.sql').read_text(), flags=re.M)[1:]
table = []
for i in range(0, len(blocks), 3):
    qid, title, sql = blocks[i:i+3]
    sql = sql.strip()
    res = q(sql)
    print(f'\n{qid} {title}\n{res.to_string(index=False)}')
    table.append((qid, title, res.to_csv(index=False).strip(), sql))
pd.DataFrame(table, columns=['q','question','answer','query']).to_csv('outputs/answer_table.csv', index=False)

# ---- unit economics ----
def econ(keys, where='since_launch'):
    return q(f"""
    select {keys}, count(*) orders, avg(gmv) gmv, avg(discount) discount,
           avg(net_revenue) net_revenue, avg(rider_cost) rider, avg(packaging_cost) packaging,
           avg(store_cost) night_store, avg(cm) cm, sum(cm) total_cm,
           avg(cm - refund_amt*0.22) cm_after_refunds
    from order_margin where {where} group by all order by all""")
band = "case when hour_ist<4 then '00-04 night' when hour_ist<10 then '04-10' when hour_ist<16 then '10-16' when hour_ist<22 then '16-22' else '22-24' end"
econ(f"{band} as hour_band").to_csv('outputs/econ_by_band.csv', index=False)
econ(f"city, {band} as hour_band").to_csv('outputs/econ_by_city_band.csv', index=False)
econ("is_night").to_csv('outputs/econ_night_day.csv', index=False)
econ("week_no, is_night").to_csv('outputs/econ_by_week.csv', index=False)
q("""select city, count(*) store_nights, count(*) filter (orders=0) empty_store_nights,
            avg(orders) orders_per_store_night, sum(store_cost) store_cost from store_nights group by 1 order by 1
  """).to_csv('outputs/store_nights.csv', index=False)

con.execute("copy (select * exclude (order_id) , order_id from order_margin) to 'data/orders.parquet' (format parquet, compression zstd)")
con.execute("copy store_nights to 'data/store_nights.parquet' (format parquet)")
con.execute("copy experiment to 'data/experiment.parquet' (format parquet)")
con.execute("copy (select customer_id, city, signup_date from customers) to 'data/customers.parquet' (format parquet)")

subprocess.run([sys.executable, 'analysis/experiment.py'], check=True)
