"""M4 experiment readout + bonus analyses. Run after run.py."""
import numpy as np, pandas as pd, duckdb, statsmodels.formula.api as smf
from scipy import stats

o = pd.read_parquet('data/orders.parquet'); e = pd.read_parquet('data/experiment.parquet')
c = pd.read_parquet('data/customers.parquet'); sn = pd.read_parquet('data/store_nights.parquet')
o['var_cm'] = o.net_revenue - o.rider_cost - o.packaging_cost          # before fixed night-store cost
rng = np.random.default_rng(7)
pre, post = o[~o.since_launch], o[o.since_launch]
night = post[post.is_night]

u = e[['customer_id','experiment_group']].merge(c, on='customer_id', how='left').set_index('customer_id')
def add(name, s): u[name] = s.reindex(u.index).fillna(0)
add('pre_orders', pre.groupby('customer_id').size()); add('pre_gmv', pre.groupby('customer_id').gmv.sum())
add('night_orders', night.groupby('customer_id').size()); add('night_gmv', night.groupby('customer_id').gmv.sum())
add('night_cm', night.groupby('customer_id').var_cm.sum())
add('day_orders', post[~post.is_night].groupby('customer_id').size())
add('total_cm', post.groupby('customer_id').var_cm.sum()); add('total_orders', post.groupby('customer_id').size())
u['converted'] = (u.night_orders > 0).astype(float)
u['conv_pct'] = 100 * u.converted
u['repeat'] = np.where(u.night_orders > 0, (u.night_orders >= 2).astype(float), np.nan)
T, C = u[u.experiment_group=='free_delivery'], u[u.experiment_group=='control']

# ---- 1. randomisation ----
bal = []
def row(metric, t, c_, p): bal.append((metric, t, c_, p))
n_t, n_c = len(T), len(C)
row('Users assigned (sample-ratio test)', n_t, n_c, stats.chisquare([n_t, n_c]).pvalue)
for city in ['Bengaluru','Mumbai','Gurugram','Hyderabad']:
    row(f'Share in {city} (%)', 100*(T.city==city).mean(), 100*(C.city==city).mean(),
        stats.chi2_contingency(pd.crosstab(u.experiment_group, u.city==city))[1])
for col, lab in [('pre_orders','Pre-launch orders per user'), ('pre_gmv','Pre-launch GMV per user')]:
    row(lab, T[col].mean(), C[col].mean(), stats.ttest_ind(T[col], C[col], equal_var=False).pvalue)
ts, cs = pd.to_datetime(T.signup_date).astype('int64'), pd.to_datetime(C.signup_date).astype('int64')
row('Signup date (mean days before launch)', (pd.Timestamp('2026-09-28')-pd.to_datetime(T.signup_date)).dt.days.mean(),
    (pd.Timestamp('2026-09-28')-pd.to_datetime(C.signup_date)).dt.days.mean(), stats.ttest_ind(ts, cs, equal_var=False).pvalue)
pd.DataFrame(bal, columns=['check','free_delivery','control','p_value']).to_csv('outputs/exp_balance.csv', index=False)

# ---- 2. effects, with 95% CI (bootstrap over users, so repeat orders are not treated as independent) ----
fee_check = night.groupby(['experiment_group','delivery_fee']).size()
print('night delivery fee by group\n', fee_check)
B = 4000
idx_t = rng.integers(0, n_t, (B, n_t)); idx_c = rng.integers(0, n_c, (B, n_c))
def boot(num, den=None):
    def stat(df, idx):
        a = df[num].to_numpy()[idx].sum(1)
        return a / (df[den].to_numpy()[idx].sum(1) if den else idx.shape[1])
    def point(df): return df[num].sum() / (df[den].sum() if den else len(df))
    t, c_ = point(T), point(C); bt, bc = stat(T, idx_t), stat(C, idx_c)
    d = bt - bc; rel = bt/bc - 1
    p = 2*stats.norm.sf(abs(t-c_)/d.std())
    return t, c_, t-c_, *np.percentile(d,[2.5,97.5]), 100*(t/c_-1), *(100*np.percentile(rel,[2.5,97.5])), p
u['one'] = 1
T, C = u[u.experiment_group=='free_delivery'].copy(), u[u.experiment_group=='control'].copy()
for df in (T, C):
    df['is_rep'] = 100 * df.repeat.fillna(0)
metrics = [('Conversion: % of assigned users with a night order','conv_pct',None),
           ('Night orders per assigned user (Q12)','night_orders',None),
           ('Night orders per converting user (frequency)','night_orders','converted'),
           ('Night repeat rate among converters, %','is_rep','converted'),
           ('Night AOV, INR','night_gmv','night_orders'),
           ('Night margin per night order before store cost, INR','night_cm','night_orders'),
           ('Night margin per assigned user before store cost, INR','night_cm',None),
           ('Day orders per assigned user (cannibalisation)','day_orders',None),
           ('All orders per assigned user','total_orders',None),
           ('All-day margin per assigned user before store cost, INR','total_cm',None)]
eff = pd.DataFrame([(m, *boot(a,b)) for m,a,b in metrics],
    columns=['metric','free','control','diff','diff_lo','diff_hi','lift_pct','lift_lo','lift_hi','p_value'])
eff.to_csv('outputs/exp_effects.csv', index=False)

# CUPED-style adjustment using pre-launch orders (variance reduction, same estimand)
x = u.assign(treat=(u.experiment_group=='free_delivery').astype(int),
             signup_days=(pd.Timestamp('2026-09-28')-pd.to_datetime(u.signup_date)).dt.days)
m = smf.ols('night_orders ~ treat + pre_orders + city + signup_days', data=x.reset_index()).fit(cov_type='HC1')
k = 'treat'
adj = (m.params[k], *m.conf_int().loc[k], m.pvalues[k])
pd.DataFrame([adj], columns=['adj_diff','lo','hi','p']).to_csv('outputs/exp_adjusted.csv', index=False)

# ---- 3. novelty: lift week by week ----
wk = []
for w in sorted(night.week_no.unique()):
    x = night[night.week_no==w].groupby('customer_id').size().reindex(u.index).fillna(0)
    a, b = x[u.experiment_group=='free_delivery'], x[u.experiment_group=='control']
    d = a.mean()-b.mean(); se = np.sqrt(a.var()/len(a)+b.var()/len(b))
    wk.append((w, w-8, a.mean(), b.mean(), 100*d/b.mean(), 100*(d-1.96*se)/b.mean(), 100*(d+1.96*se)/b.mean()))
wk = pd.DataFrame(wk, columns=['week_no','week_since_launch','free','control','lift_pct','lo','hi'])
wk.to_csv('outputs/exp_weekly.csv', index=False)
# user x week panel: does the treatment effect change with time? (errors clustered by user)
pan = night.groupby(['customer_id','week_no']).size().unstack(fill_value=0).reindex(u.index, fill_value=0).stack().rename('n').reset_index()
pan.columns = ['customer_id','week_no','n']
pan['t'] = pan.customer_id.map(u.experiment_group=='free_delivery').astype(int); pan['wk'] = pan.week_no-9
pm = smf.ols('n ~ t*wk', data=pan).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(pan.customer_id)[0]})
pd.DataFrame([('change in free-minus-control night orders per user, per week', pm.params['t:wk'], *pm.conf_int().loc['t:wk'], pm.pvalues['t:wk'])],
             columns=['term','coef','lo','hi','p']).to_csv('outputs/exp_trend.csv', index=False)

# by city (exploratory)
het = []
for city, g in u.groupby('city'):
    a, b = g[g.experiment_group=='free_delivery'].night_orders, g[g.experiment_group=='control'].night_orders
    d = a.mean()-b.mean(); se = np.sqrt(a.var()/len(a)+b.var()/len(b))
    het.append((city, a.mean(), b.mean(), 100*d/b.mean(), 100*(d-1.96*se)/b.mean(), 100*(d+1.96*se)/b.mean()))
pd.DataFrame(het, columns=['city','free','control','lift_pct','lo','hi']).to_csv('outputs/exp_city.csv', index=False)

# ---- 4. scenarios: whole user base all-free vs all-charged (store cost fixed) ----
store = sn.store_cost.sum(); N = len(u); sc = []
for name, df in [('Free night delivery for everyone', T), ('Charge INR 25 for everyone', C)]:
    orders = df.night_orders.mean()*N; vm = df.night_cm.mean()*N
    sc.append((name, orders, vm, store, vm-store, (vm-store)/orders))
pd.DataFrame(sc, columns=['scenario_8_weeks','night_orders','margin_before_store','store_cost','night_margin','per_order']).to_csv('outputs/scenarios.csv', index=False)
# store consolidation: what share of a city's night orders must survive for 2 night stores to beat 4
cons = []
for city, g in night.groupby('city'):
    n, v = len(g), g.var_cm.mean(); s4 = sn[sn.city==city].store_cost.sum()
    cons.append((city, n, v, n*v-s4, n/224, 2300/v, 100*(s4/2)/(n*v), n*v-s4/2, 0.8*n*v-s4/2))
pd.DataFrame(cons, columns=['city','night_orders','margin_per_order_before_store','pnl_4_stores','orders_per_store_night','breakeven_orders_per_store_night','required_retention_pct_2_stores','pnl_2_stores_100pct','pnl_2_stores_80pct']).to_csv('outputs/consolidation.csv', index=False)

# ---- 5. steady state: weeks 13-16, everyone pays INR 25 (control behaviour scaled to all users) ----
ctl = u[u.experiment_group=='control']; last = night[(night.week_no>=13)&(night.experiment_group=='control')]
plan = []
for city in ['Bengaluru','Mumbai','Gurugram','Hyderabad']:
    g = last[last.city==city]
    orders = len(g)/4/(ctl.city==city).sum()*(u.city==city).sum(); v = g.var_cm.mean(); s4 = 4*7*2300
    plan.append((city, orders, orders/28, v, s4/7/4/v*1, orders*v-s4, orders*v-s4/2, 0.8*orders*v-s4/2))
plan = pd.DataFrame(plan, columns=['city','night_orders_per_week','orders_per_store_night','margin_per_order_before_store','breakeven_orders_per_store_night','weekly_pnl_4_stores','weekly_pnl_2_stores_100pct','weekly_pnl_2_stores_80pct'])
plan['breakeven_orders_per_store_night'] = 2300/plan.margin_per_order_before_store
plan.to_csv('outputs/steady_state_plan.csv', index=False)

# ---- bonus 1: do night users order more during the day too? ----
u['night_user'] = u.night_orders > 0
add('pre_day', pre[~pre.is_night].groupby('customer_id').size())
b1 = u.groupby('night_user')[['pre_day','day_orders']].mean()
b1['users'] = u.groupby('night_user').size(); b1['change_pct'] = 100*(b1.day_orders/b1.pre_day-1)
b1.reset_index().to_csv('outputs/bonus_day_orders.csv', index=False)
did = u.assign(chg=u.day_orders-u.pre_day, nu=u.night_user.astype(int))
dm = smf.ols('chg ~ nu', data=did).fit(cov_type='HC1')
pd.DataFrame([(dm.params.nu, *dm.conf_int().loc['nu'], dm.pvalues.nu)], columns=['did','lo','hi','p']).to_csv('outputs/bonus_did.csv', index=False)

# ---- bonus 2: 4-week night demand forecast ----
d = night.groupby(['order_date','city']).size().unstack().asfreq('D').fillna(0)
d['All'] = d.sum(axis=1)
def fit_predict(y, h):
    """level = mean of last 28 days; weekday factors from all training days (no trend)."""
    dow = y.groupby(y.index.dayofweek).mean() / y.mean()
    idx = pd.date_range(y.index[-1]+pd.Timedelta('1D'), periods=h)
    return pd.Series(y.iloc[-28:].mean()*dow.reindex(idx.dayofweek).to_numpy(), index=idx)
fc, acc = [], []
for col in d.columns:
    y = d[col]; train, test = y.iloc[:-14], y.iloc[-14:]
    p = fit_predict(train, 14); naive = np.tile(train.iloc[-7:].to_numpy(), 2)
    resid = (test-p).to_numpy(); sd = resid.std()
    acc.append((col, 100*np.abs(resid).sum()/test.sum(), 100*np.abs(test.to_numpy()-naive).sum()/test.sum()))
    f = fit_predict(y, 28)
    fc += [(dt.date(), col, v, max(v-1.96*sd,0), v+1.96*sd) for dt, v in f.items()]
pd.DataFrame(fc, columns=['date','city','forecast','lo','hi']).to_csv('outputs/forecast.csv', index=False)
pd.DataFrame(acc, columns=['city','model_wape_pct','naive_wape_pct']).to_csv('outputs/forecast_accuracy.csv', index=False)
