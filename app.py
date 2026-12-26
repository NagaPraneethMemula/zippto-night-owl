"""Zippto Night Owl dashboard.  streamlit run app.py"""
import re
import numpy as np, pandas as pd, plotly.express as px, streamlit as st

st.set_page_config(page_title='Zippto Night Owl', layout='wide')
COL = {'Night': '#f47230', 'Day': '#257de0', 'free_delivery': '#00a888', 'control': '#6a4ce2'}
BANDS = ['00-04 night', '04-10', '10-16', '16-22', '22-24']

@st.cache_data
def load():
    o = pd.read_parquet('data/orders.parquet')
    o['band'] = pd.cut(o.hour_ist, [-1, 3, 9, 15, 21, 23], labels=BANDS).astype(str)
    o['period'] = np.where(o.is_night, 'Night', 'Day')
    return o, pd.read_parquet('data/experiment.parquet'), pd.read_parquet('data/store_nights.parquet')

o, exp, sn = load()

def kpis(d):
    if d.empty:
        return dict(orders=0, gmv=0, aov=np.nan, margin=np.nan, repeat=np.nan, ontime=np.nan, refund=np.nan, netgmv=0)
    per_cust = d.groupby('customer_id').size()
    return dict(orders=len(d), gmv=d.gmv.sum(), netgmv=(d.gmv - d.refund_amt).sum(), aov=d.gmv.mean(),
                margin=d.cm.mean(), repeat=100 * (per_cust >= 2).mean(), ontime=100 * d.on_time.mean(),
                refund=100 * d.refund_amt.sum() / d.gmv.sum())

def table(d, by):
    """Same KPI definitions, grouped."""
    g = d.assign(late=d.on_time.astype(float)).groupby(by, observed=True)
    t = g.agg(orders=('gmv', 'size'), gmv=('gmv', 'sum'), refunds=('refund_amt', 'sum'), aov=('gmv', 'mean'),
              margin_per_order=('cm', 'mean'), total_margin=('cm', 'sum'), on_time_pct=('late', 'mean'))
    t['on_time_pct'] *= 100
    pc = d.groupby(by + ['customer_id'], observed=True).size()
    t['repeat_rate_pct'] = (pc >= 2).groupby(level=list(range(len(by)))).mean() * 100
    t['net_gmv'] = t.gmv - t.refunds
    return t.reset_index()[by + ['orders', 'gmv', 'net_gmv', 'aov', 'margin_per_order', 'total_margin', 'repeat_rate_pct', 'on_time_pct']]

NUMFMT = {'gmv': '{:,.0f}', 'net_gmv': '{:,.0f}', 'total_margin': '{:,.0f}', 'orders': '{:,.0f}', 'aov': '{:,.2f}',
          'margin_per_order': '{:,.2f}', 'repeat_rate_pct': '{:.1f}', 'on_time_pct': '{:.1f}'}
show = lambda t: st.dataframe(t.style.format({k: v for k, v in NUMFMT.items() if k in t}), hide_index=True, width='stretch')

# ---------------- filters ----------------
st.title('Zippto Night Owl: does 00:00-04:00 delivery pay?')
f = st.columns([2, 2, 3, 2])
cities = f[0].multiselect('City', sorted(o.city.unique()), placeholder='All cities')
bands = f[1].multiselect('Hour band (IST)', BANDS, placeholder='All hours')
weeks = f[2].slider('Week (launch = week 9)', 1, int(o.week_no.max()), (9, int(o.week_no.max())))
group = f[3].selectbox('Experiment group', ['All', 'free_delivery', 'control'])
d = o[o.week_no.between(*weeks)]
if cities: d = d[d.city.isin(cities)]
if bands: d = d[d.band.isin(bands)]
if group != 'All': d = d[d.experiment_group == group]

tab_over, tab_drill, tab_exp, tab_fc, tab_ask = st.tabs(['Overview', 'Drill-down', 'Experiment', 'Night forecast', 'Ask the data'])

with tab_over:
    k = kpis(d); c = st.columns(6)
    c[0].metric('Delivered orders', f"{k['orders']:,}")
    c[1].metric('GMV', f"₹{k['gmv']/1e7:,.2f} Cr")
    c[2].metric('AOV', f"₹{k['aov']:,.0f}")
    c[3].metric('Margin per order', f"₹{k['margin']:,.2f}")
    c[4].metric('Repeat rate', f"{k['repeat']:.1f}%", help='Customers in the current selection with 2+ orders in it')
    c[5].metric('On-time', f"{k['ontime']:.1f}%", help='Promise is 10 min by day, 15 min at night')
    st.caption('Margin = 22% × (GMV − discount) + delivery fee − rider − packaging − night-store cost (₹2,300 per store-night, '
               'spread over that night\'s orders). Refunds are shown in net GMV, not deducted from margin.')
    if d.empty:
        st.info('No orders match these filters.')
    else:
        show(table(d, ['period']))
        w = table(d, ['week_no', 'period'])
        for col, (metric, title) in zip(st.columns(2) + st.columns(2),
                [('orders', 'Orders per week'), ('margin_per_order', 'Margin per order, ₹'), ('aov', 'AOV, ₹'), ('on_time_pct', 'On-time, %')]):
            fig = px.line(w, x='week_no', y=metric, color='period', color_discrete_map=COL, markers=True, title=title)
            fig.update_layout(height=300, margin=dict(t=40, b=10), legend_title=None, xaxis_title='week', yaxis_title=None)
            col.plotly_chart(fig, width='stretch')

with tab_drill:
    st.subheader('City → store → day → order')
    if d.empty:
        st.info('No orders match these filters.')
    else:
        show(table(d, ['city']))
        city = st.selectbox('Drill into city', sorted(d.city.unique()))
        dc = d[d.city == city]
        show(table(dc, ['store_id']))
        store = st.selectbox('Drill into store', sorted(dc.store_id.unique()))
        ds = dc[dc.store_id == store]
        show(table(ds, ['order_date']))
        day = st.selectbox('Drill into day', sorted(pd.to_datetime(ds.order_date).dt.date.unique()))
        orders = ds[pd.to_datetime(ds.order_date) == pd.Timestamp(day)].sort_values('ts_ist')
        st.dataframe(orders[['order_id', 'ts_ist', 'customer_id', 'experiment_group', 'gmv', 'discount', 'delivery_fee',
                             'refund_amt', 'delivered_minutes', 'promised_minutes', 'net_revenue', 'rider_cost',
                             'packaging_cost', 'store_cost', 'cm']].round({c: 2 for c in ['gmv', 'discount', 'net_revenue', 'store_cost', 'cm', 'refund_amt']}), hide_index=True, width='stretch')

with tab_exp:
    st.subheader('Free night delivery vs control (since launch)')
    st.caption('Per assigned user, including users with no orders. City filter applies; other filters do not.')
    cu = pd.read_parquet('data/customers.parquet')
    a = exp.merge(cu[['customer_id', 'city']], on='customer_id')
    if cities: a = a[a.city.isin(cities)]
    n = o[o.is_night & o.since_launch]
    if cities: n = n[n.city.isin(cities)]
    g = n.assign(var_cm=n.net_revenue - n.rider_cost - n.packaging_cost).groupby('experiment_group')
    users = a.groupby('experiment_group').size()
    t = pd.DataFrame({'assigned_users': users,
                      'conversion_pct': 100 * g.customer_id.nunique() / users,
                      'night_orders_per_user': g.size() / users,
                      'night_aov': g.gmv.mean(),
                      'margin_per_night_order_before_store': g.var_cm.mean(),
                      'margin_per_user_before_store': g.var_cm.sum() / users}).reset_index()
    st.dataframe(t.round(3), hide_index=True, width='stretch')
    wk = (n.groupby(['week_no', 'experiment_group']).size() / users).rename('per_user').reset_index()
    fig = px.line(wk, x='week_no', y='per_user', color='experiment_group', color_discrete_map=COL, markers=True,
                  title='Night orders per assigned user, by week: the lift fades to zero')
    fig.update_yaxes(rangemode='tozero'); st.plotly_chart(fig, width='stretch')
    st.markdown('**Effects with 95% confidence intervals (all cities)**')
    st.dataframe(pd.read_csv('outputs/exp_effects.csv').round(4), hide_index=True, width='stretch')

with tab_fc:
    st.subheader('4-week night demand forecast (orders per day)')
    fc = pd.read_csv('outputs/forecast.csv', parse_dates=['date'])
    pick = st.selectbox('Series', ['All', 'Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad'])
    hist = o[o.is_night & o.since_launch]
    if pick != 'All': hist = hist[hist.city == pick]
    h = hist.groupby('order_date').size().rename('orders').reset_index().rename(columns={'order_date': 'date'})
    f1 = fc[fc.city == pick]
    fig = px.line(h, x='date', y='orders'); fig.update_traces(line_color='#f47230', name='actual', showlegend=True)
    fig.add_scatter(x=f1.date, y=f1.hi, line_width=0, showlegend=False, hoverinfo='skip')
    fig.add_scatter(x=f1.date, y=f1.lo, line_width=0, fill='tonexty', fillcolor='rgba(37,125,224,.15)', name='95% band')
    fig.add_scatter(x=f1.date, y=f1.forecast, line_color='#257de0', name='forecast')
    fig.update_yaxes(rangemode='tozero'); st.plotly_chart(fig, width='stretch')
    st.caption('Method: mean of the last 28 days × weekday factor, no trend. Backtest error on the final 14 days '
               '(WAPE) is below, next to a repeat-last-week baseline.')
    st.dataframe(pd.read_csv('outputs/forecast_accuracy.csv').round(1), hide_index=True)

# ---------------- ask the data (rule based, no external API) ----------------
METRICS = [(r'net gmv', 'net_gmv'), (r'gmv|sales|revenue', 'gmv'), (r'aov|average order|basket', 'aov'),
           (r'total margin|total profit|how much .*(lose|lost|burn)', 'total_margin'), (r'margin|profit|burn', 'margin_per_order'),
           (r'repeat', 'repeat_rate_pct'), (r'on.?time|late', 'on_time_pct'), (r'order|volume|demand', 'orders')]
DIMS = [(r'by city|per city|which city|each city', 'city'), (r'by store|per store|which store', 'store_id'),
        (r'by week|weekly|per week|trend', 'week_no'), (r'by group|free.*(vs|versus).*control|experiment', 'experiment_group'),
        (r'by hour', 'hour_ist'), (r'by band', 'band'), (r'night.*(vs|versus|and).*day|day.*(vs|versus|and).*night', 'period')]

def ask(question):
    s = question.lower()
    metric = next((m for p, m in METRICS if re.search(p, s)), None)
    if not metric:
        return None
    dims = [c for p, c in DIMS if re.search(p, s)]
    x, notes = o, []
    if 'period' not in dims:
        if re.search(r'\bnight', s): x = x[x.is_night]; notes.append('night orders')
        elif re.search(r'\bday(time)?\b', s): x = x[~x.is_night]; notes.append('day orders')
    for c in o.city.unique():
        if c.lower() in s: x = x[x.city == c]; notes.append(c)
    if 'experiment_group' not in dims:
        if 'free' in s: x = x[x.experiment_group == 'free_delivery']; notes.append('free_delivery group')
        elif 'control' in s: x = x[x.experiment_group == 'control']; notes.append('control group')
    m = re.search(r'week (\d+)', s)
    if m: x = x[x.week_no == int(m[1])]; notes.append(f'week {m[1]}')
    elif 'all 16' in s or 'all time' in s: notes.append('all 16 weeks')
    elif 'before launch' in s: x = x[~x.since_launch]; notes.append('before launch')
    else: x = x[x.since_launch]; notes.append('since launch')
    if x.empty:
        return metric, dims, notes, pd.DataFrame()
    t = table(x.assign(all='all'), dims or ['all'])
    return metric, dims, notes, t[(dims or []) + [metric]].sort_values(metric, ascending=False)

with tab_ask:
    st.subheader('Ask the data')
    st.caption('A rule-based question parser over the cleaned orders (no language model). It states how it read the question; check that line. '
               'It ignores the filters above. Examples: "margin per order by city at night", "on-time night vs day", "orders by week free vs control".')
    question = st.chat_input('Ask about orders, GMV, AOV, margin, repeat or on-time')
    if question:
        st.chat_message('user').write(question)
        r = ask(question)
        with st.chat_message('assistant'):
            if r is None:
                st.write('I can answer on orders, GMV, net GMV, AOV, margin, repeat rate and on-time %. Name one of those.')
            else:
                metric, dims, notes, t = r
                st.write(f"Read as: **{metric}**" + (f" by {', '.join(dims)}" if dims else '') + f" · {', '.join(notes)}")
                if t.empty:
                    st.info('No matching orders.')
                else:
                    show(t)
