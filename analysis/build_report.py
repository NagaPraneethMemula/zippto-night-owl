"""Build report.pdf (memo first) from the files in outputs/. Run after run.py."""
import pandas as pd, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import *
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from xml.sax.saxutils import escape
from matplotlib import font_manager

reg = font_manager.findfont('DejaVu Sans'); bold = font_manager.findfont('DejaVu Sans:bold'); mono = font_manager.findfont('DejaVu Sans Mono')
for n, p in [('R', reg), ('B', bold), ('M', mono)]: pdfmetrics.registerFont(TTFont(n, p))
pdfmetrics.registerFontFamily('R', normal='R', bold='B')
ss = getSampleStyleSheet()
P = ParagraphStyle('p', parent=ss['Normal'], fontName='R', fontSize=9.6, leading=13.2, spaceAfter=5)
S = ParagraphStyle('s', parent=P, fontSize=7.8, leading=10, spaceAfter=0)
H1 = ParagraphStyle('h1', parent=P, keepWithNext=1, fontName='B', fontSize=15, leading=19, spaceAfter=6)
H2 = ParagraphStyle('h2', parent=P, keepWithNext=1, fontName='B', fontSize=11, leading=14, spaceBefore=7, spaceAfter=4)
CODE = ParagraphStyle('c', parent=P, fontName='M', fontSize=7, leading=8.6, backColor=colors.HexColor('#f4f4f4'), borderPadding=4, leftIndent=4, spaceAfter=10)
W = A4[0] - 80
read = lambda n: pd.read_csv(f'outputs/{n}.csv')
story = []
add = story.append
p = lambda t, st=P: add(Paragraph(t, st))
bl = lambda items: [p(f'• {t}', ParagraphStyle('b', parent=P, leftIndent=10, firstLineIndent=-8, spaceAfter=3)) for t in items]
def tbl(rows, widths=None):
    data = [[Paragraph(f'<b>{escape(str(c))}</b>' if i == 0 else escape(str(c)), S) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=[W*w for w in widths] if widths else None, repeatRows=1)
    t.setStyle(TableStyle([('LINEBELOW', (0,0), (-1,0), 0.8, colors.black), ('LINEBELOW', (0,1), (-1,-1), 0.25, colors.HexColor('#cccccc')),
                           ('VALIGN', (0,0), (-1,-1), 'TOP'), ('TOPPADDING', (0,0), (-1,-1), 2), ('BOTTOMPADDING', (0,0), (-1,-1), 2)]))
    add(t); add(Spacer(1, 7))
f2 = lambda x: f'{x:,.2f}'; f0 = lambda x: f'{x:,.0f}'

# ================= page 1: CFO memo =================
p('Memo to the CFO: Night Owl (00:00-04:00)', H1)
p('Basis: 316,981 delivered orders; night launch 28 Sep to 22 Nov 2026 (8 weeks, 4 cities, 16 night stores).', S); add(Spacer(1, 6))
p('Decision', H2)
p('<b>Nights as run today burn cash. Do not shut them everywhere; fix price and footprint, then gate on results.</b>')
bl(['<b>Now:</b> end free night delivery and charge the ₹25 fee to everyone.',
    '<b>Bengaluru and Mumbai:</b> keep 4 night stores each.',
    '<b>Gurugram and Hyderabad:</b> run nights from 2 stores for 8 weeks. Close night delivery in a city that keeps under 90% of its orders, or has a negative weekly night margin in weeks 5-8.'])
p('Evidence', H2)
p('<b>1. Night orders lose money.</b> Margin per order is −₹21.52 at night against +₹97.17 by day; the 8-week night loss is ₹6.3 lakh. Before store cost a night order earns ₹48.71, but the ₹2,300 store-night spread over 33 orders costs ₹70.23. Gurugram (−₹50.65) and Hyderabad (−₹52.14) cause 84% of the loss.')
p('<b>2. Free delivery did not buy a lasting habit.</b> Night orders per user were 14.85% higher than control over 8 weeks (95% CI 10-20%), but the lift fell from 37% in week 1 to 0% in week 8. Conversion and basket size did not move. It cut night margin per user by 31% before store cost.')
p('<b>3. Growth is right about one thing: paid night demand holds, and it adds to day sales.</b> Control users, who pay ₹25, ordered at a steady weekly rate. 86% of night customers ordered at night at least twice. Weekly day volume stayed at its pre-launch level after nights opened, and day orders did not differ between the experiment groups.')
p('What the plan is worth (weekly, using paying users\' behaviour in weeks 13-16)', H2)
tbl([['Set-up', 'Night margin per week'],
     ['Today (actual, week 16)', '−₹80,000'],
     ['Fee for everyone, 16 stores', '−₹43,000'],
     ['Plan: fee + 2 stores in Gurugram and Hyderabad, all their orders kept', '+₹21,000'],
     ['Same plan, those two cities keep 80% of orders', '+₹6,000']], [0.7, 0.3])
p('Risks', H2)
bl(['<b>Refunds.</b> The margin formula given does not deduct them. If each refunded rupee is lost cash, night margin is −₹34.44 per order and the plan above loses about ₹23,000 a week instead of making money. Confirm the accounting; night refunds (2.72% vs 1.81% by day) need a fix either way.',
    '<b>Capacity.</b> Two stores must absorb four stores\' orders over longer distances. Night delivery already averages 12.5 minutes against 9.1 by day, and only 28% arrive within 10 minutes. The 80% on-time figure is against a looser 15-minute promise.',
    '<b>Price reaction.</b> Removing a free offer may upset users who had it; the experiment did not test taking it away.',
    '<b>Short window.</b> Eight weeks, one season. Re-read at week 16 after launch.'])
add(PageBreak())

# ================= data quality =================
p('1. Data quality (M1)', H1)
tbl([['Issue', 'Rows affected', 'Fix']] + [[r.issue, f0(r.rows_affected), r.fix] for r in read('data_quality').itertuples()], [0.45, 0.14, 0.41])
p('Counts before and after', H2)
tbl([['Step', 'Rows left']] + [[r.step, f0(r.rows)] for r in read('cleaning_funnel').itertuples()], [0.6, 0.2])
p('Cleaning decisions', H2)
bl(['Deduplicate after converting time and city, because copies of one order differ only in those fields. Checked: no order_id has two disagreeing copies.',
    'A refund is netted against its original order and takes that order\'s date and night/day label (refund rows are stamped exactly 6 hours later).',
    'Checked with zero exceptions: refund without a delivered original, refund larger than the order, order city differing from store city, night order at a non-night store.'])

# ================= unit economics =================
p('2. Unit economics (M2), since launch, ₹ per order', H1)
p('Margin = 22% × (GMV − discount) + delivery fee − rider (by IST hour) − ₹7 packaging − store cost. Store cost = ₹2,300 × 16 stores × 56 nights = ₹20,60,800, spread over each store-night\'s orders. All 896 store-nights had orders.')
def econ(df, lead):
    rows = [lead + ['Orders','GMV','Net rev.','Rider','Pack','Store','Margin']]
    for r in df.itertuples():
        rows.append([getattr(r, c) for c in (['city'] if 'City' in lead else [])] + [r.hour_band, f0(r.orders), f0(r.gmv), f2(r.net_revenue), f2(r.rider), f2(r.packaging), f2(r.night_store), f2(r.cm)])
    return rows
tbl(econ(read('econ_by_band'), ['Hour band']))
p('<b>Are night orders margin-positive? No.</b> They are positive before the store (₹48.71) and negative after it (−₹21.52). Break-even needs about 47 orders per store-night at today\'s fee mix; the average is 33.')
p('By city and hour band', H2)
tbl(econ(read('econ_by_city_band'), ['City','Hour band']), [0.13,0.13,0.1,0.09,0.11,0.1,0.08,0.11,0.11])

# ================= 12 questions =================
p('3. The 12 questions (M3)', H1)
p('Queries run on the tables built by sql/01_clean.sql. All 12 results were reproduced by a second, separately written pandas computation.')
short = {
 'Q1':'316,981','Q2':'1 Bengaluru ₹32,123,771.74; 2 Mumbai ₹29,164,027.49; 3 Gurugram ₹17,017,372.66; 4 Hyderabad ₹16,815,852.52',
 'Q3':'16.89%','Q4':'Night ₹475.08; day ₹575.30','Q5':'Night 80.31%; day 66.58%','Q6':'Night −₹21.52; day ₹97.17',
 'Q7':'Hyderabad (−₹52.14)','Q8':'85.72% (7,687 of 8,968)','Q9':'Night 2.72%; day 1.81%','Q10':'3,702','Q11':'102,224',
 'Q12':'Free delivery 0.7467; control 0.6501; lift +14.85%'}
at = read('answer_table')
tbl([['#','Question','Answer']] + [[r.q, r.question, short[r.q]] for r in at.itertuples()], [0.06,0.47,0.47])
p('Queries', H2)
for r in at.itertuples():
    add(KeepTogether([Paragraph(f'<b>{r.q}. {escape(r.question)}</b>', S), Spacer(1,5), Preformatted(r.query, CODE)]))

# ================= experiment =================
p('4. Experiment readout: free night delivery vs control (M4)', H1)
p('Unit: the assigned customer (42,000), including those who never ordered. 95% intervals from 4,000 bootstrap resamples of users. Delivery fee check: every night order in the free group paid ₹0 and every control night order paid ₹25.')
p('Randomisation', H2)
tbl([['Check','Free delivery','Control','p']] + [[r.check, f2(r.free_delivery), f2(r.control), f'{r.p_value:.3f}'] for r in read('exp_balance').itertuples()], [0.52,0.18,0.18,0.12])
p('Groups are balanced on size, city and pre-launch behaviour. Signup date differs by about 3 days (p = 0.009). Adjusting for it, plus city and pre-launch orders, leaves the effect unchanged: +{:.4f} night orders per user (95% CI {:.4f} to {:.4f}).'.format(*read('exp_adjusted').iloc[0][['adj_diff','lo','hi']]))
p('Effects', H2)
def num(x): return f'{x:,.4f}' if abs(x) < 10 else f'{x:,.2f}'
tbl([['Metric','Free','Control','Difference (95% CI)','Lift %','p']] + [[r.metric, num(r.free), num(r.control), f'{num(r.diff)} ({num(r.diff_lo)} to {num(r.diff_hi)})', f'{r.lift_pct:+.1f}', '<0.001' if r.p_value < .001 else f'{r.p_value:.3f}'] for r in read('exp_effects').rename(columns={'diff':'diff'}).itertuples()], [0.33,0.1,0.1,0.27,0.09,0.11])
p('Margins here exclude the fixed store cost, which does not depend on which group a user is in.')
p('Novelty effect', H2)
w = read('exp_weekly')
fig, ax = plt.subplots(figsize=(7, 2.6), dpi=200)
ax.errorbar(w.week_since_launch, w.lift_pct, yerr=[w.lift_pct-w.lo, w.hi-w.lift_pct], color='#f47230', marker='o', capsize=3, lw=2)
ax.axhline(0, color='#666', lw=.8); ax.set_xlabel('week since launch'); ax.set_ylabel('lift in night orders per user, %')
ax.spines[['top','right']].set_visible(False); plt.tight_layout(); plt.savefig('outputs/novelty.png'); plt.close()
add(Image('outputs/novelty.png', width=W, height=W*2.6/7))
t = read('exp_trend').iloc[0]
p(f'The lift shrinks by {-t.coef:.4f} night orders per user each week (95% CI {-t.hi:.4f} to {-t.lo:.4f}; p < 0.001, errors clustered by user). By week 8 it is {abs(round(w.lift_pct.iloc[-1],1)):.1f}% ({w.lo.iloc[-1]:.0f}% to {w.hi.iloc[-1]:.0f}%). The 8-week average therefore overstates what free delivery would do from here.')
p('By city (exploratory, not corrected for multiple comparisons)', H2)
tbl([['City','Free','Control','Lift %','95% CI']] + [[r.city, num(r.free), num(r.control), f'{r.lift_pct:.1f}', f'{r.lo:.1f} to {r.hi:.1f}'] for r in read('exp_city').itertuples()], [0.25,0.15,0.15,0.15,0.3])
p('Could the result be wrong?', H2)
bl(['<b>Novelty</b> is the main threat to reading +14.85% as a lasting effect (above).',
    '<b>Interference:</b> both groups share stores and riders, so extra free-group orders could slow or crowd control orders. User-level randomisation cannot rule this out.',
    '<b>Zero at week 8 is not proof of zero:</b> the weekly interval is wide (about ±7 points).',
    '<b>One-way test:</b> it measures adding a free offer, not withdrawing one.'])

# ================= dashboard, plan, bonus =================
p('5. Dashboard (M5)', H1)
p('Streamlit app (app.py); the live link is at the top of the repository README. Filters: city, hour band, week, experiment group. Shows orders, GMV, AOV, margin per order, repeat rate and on-time %, with drill-down from city to store to day to order.')
p('6. How the plan was sized (supports M6)', H1)
p('Orders per week = control group night orders per user in weeks 13-16, scaled to all users in the city. Margin per order is control\'s, before store cost. Assumes control behaviour holds when everyone pays.')
tbl([['City','Orders/week','Per store-night','Break-even','P&L 4 stores','P&L 2 stores, 100%','P&L 2 stores, 80%']] +
    [[r.city, f0(r.night_orders_per_week), f'{r.orders_per_store_night:.1f}', f'{r.breakeven_orders_per_store_night:.1f}', f0(r.weekly_pnl_4_stores), f0(r.weekly_pnl_2_stores_100pct), f0(r.weekly_pnl_2_stores_80pct)] for r in read('steady_state_plan').itertuples()])
p('7. Bonus', H1)
p('Do night users order more by day?', H2)
tbl([['Customer type','Users','Day orders before (8 wk)','Day orders since (8 wk)','Change %']] +
    [['Night orderer' if r.night_user else 'No night order', f0(r.users), f'{r.pre_day:.3f}', f'{r.day_orders:.3f}', f'{r.change_pct:+.1f}'] for r in read('bonus_day_orders').itertuples()])
d = read('bonus_did').iloc[0]
p(f'No. Night orderers placed about as many day orders as others. Difference in the change: {d["did"]:.3f} orders per user (95% CI {d.lo:.3f} to {d.hi:.3f}). Night users select themselves, so this is descriptive.')
p('4-week night demand forecast (23 Nov to 20 Dec 2026)', H2)
fc = read('forecast'); fc['week'] = (pd.to_datetime(fc.date) - pd.Timestamp('2026-11-23')).dt.days // 7 + 1
g = fc.groupby(['city','week']).forecast.sum().unstack(); acc = read('forecast_accuracy').set_index('city')
tbl([['City','Week 1','Week 2','Week 3','Week 4','Backtest error %','Last-week baseline %']] +
    [[c] + [f0(v) for v in g.loc[c]] + [f'{acc.loc[c].model_wape_pct:.1f}', f'{acc.loc[c].naive_wape_pct:.1f}'] for c in ['Bengaluru','Mumbai','Gurugram','Hyderabad','All']])
p('Flat forecast: 28-day mean with weekday factors. It beats the baseline overall and in three cities, not in Mumbai. It assumes today\'s free-delivery split continues; with the fee for all, expect about the paid-demand level in section 6.')
p('Ask the data', H2)
p('A dashboard tab that answers typed questions such as "margin per order by city at night". It is a rule-based parser, not a language model, and prints how it read each question.')

# ================= AI judgment =================
p('8. AI judgment (M7)', H1)
p('<b>Where AI helped.</b> Claude (Anthropic) profiled the data, wrote the cleaning SQL, the experiment and forecast code and the dashboard, and drafted this report.')
p('<b>How it was checked.</b> Assertions in run.py stop the run on bad duplicates, unmapped cities or orphan refunds. A second AI agent, without access to the first code, recomputed the 12 answers from the raw files and matched all of them. The dashboard was run and its night/day figures compared with the SQL. A second AI agent is not a human review.')
p('<b>One place it was wrong.</b> In the store consolidation table, the first version of the column "minimum share of orders 2 stores must keep" was computed as one minus the needed share. It showed −3% for Gurugram and Hyderabad, which is impossible for a share to keep. The correct value is about 103% at today\'s fee mix: two stores would not break even there without the fee change. The label and formula were fixed before any conclusion used them.')
p('<b>A trap avoided.</b> An exact-row duplicate check finds only 1,133 of the 3,702 duplicates, because copies differ in time zone and city spelling.')

def foot(c, doc):
    c.setFont('R', 7); c.drawRightString(A4[0]-40, 22, str(doc.page))
SimpleDocTemplate('report.pdf', pagesize=A4, leftMargin=40, rightMargin=40, topMargin=36, bottomMargin=36,
                  title='Zippto Night Owl report').build(story, onFirstPage=foot, onLaterPages=foot)
