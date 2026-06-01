import psycopg2
import pandas as pd
import numpy as np
from datetime import datetime

DB = dict(host='localhost', port=5432, dbname='bluestock_dw', user='tanishqyadav')
conn = psycopg2.connect(**DB)

print("=== ML Health Scoring Engine ===\n")

def safe_float(val):
    try: return float(val)
    except: return None

# Load all data
pl = pd.read_sql("SELECT * FROM fact_profit_loss", conn)
bs = pd.read_sql("SELECT * FROM fact_balance_sheet", conn)
cf = pd.read_sql("SELECT * FROM fact_cash_flow", conn)
companies = pd.read_sql("SELECT symbol FROM dim_company", conn)

for df in [pl, bs, cf]:
    for col in df.columns:
        if col not in ['symbol','year_label']:
            df[col] = pd.to_numeric(df[col], errors='coerce')

print(f"✓ Loaded data for {len(companies)} companies\n")

scores = []
for symbol in companies['symbol']:
    pl_c = pl[pl['symbol']==symbol].copy()
    bs_c = bs[bs['symbol']==symbol].copy()
    cf_c = cf[cf['symbol']==symbol].copy()

    # 1. Profitability Score (25 pts)
    opm = pl_c['opm_pct'].dropna()
    roe = float(pd.read_sql(f"SELECT roe_pct FROM dim_company WHERE symbol='{symbol}'", conn).iloc[0,0] or 0)
    npm = pl_c['net_profit_margin_pct'].dropna()
    prof = 0
    if len(opm): prof += min(opm.mean()/30*15, 15)
    if roe: prof += min(roe/25*10, 10)
    prof = round(min(prof, 25), 2)

    # 2. Growth Score (20 pts)
    sales = pl_c['sales'].dropna()
    growth = 0
    if len(sales) >= 2:
        g = (sales.iloc[-1] - sales.iloc[0]) / abs(sales.iloc[0]) * 100 if sales.iloc[0] else 0
        growth = min(max(g/15*20, 0), 20)
    growth = round(growth, 2)

    # 3. Leverage Score (20 pts)
    dte = bs_c['debt_to_equity'].dropna()
    leverage = 20
    if len(dte):
        d = dte.iloc[-1]
        if d <= 0.1: leverage = 20
        elif d >= 2: leverage = 0
        else: leverage = round(20 * (1 - (d-0.1)/1.9), 2)

    # 4. Cash Flow Score (15 pts)
    ocf = cf_c['operating_activity'].dropna()
    np_vals = pl_c['net_profit'].dropna()
    cashflow = 0
    if len(ocf) and len(np_vals):
        ccr = ocf.mean() / np_vals.mean() if np_vals.mean() else 0
        cashflow = round(min(max(ccr/1.2*15, 0), 15), 2)

    # 5. Dividend Score (10 pts)
    div = pl_c['dividend_payout_pct'].dropna()
    dividend = 0
    if len(div):
        paid = (div > 0).sum() / len(div)
        dividend = round(min(paid * 10, 10), 2)

    # 6. Trend Score (10 pts)
    trend = 0
    if len(sales) >= 3:
        x = np.arange(len(sales))
        slope = np.polyfit(x, sales.values, 1)[0]
        trend = round(min(max(slope/sales.mean()*100 if sales.mean() else 0, 0), 10), 2)

    total = round(prof + growth + leverage + cashflow + dividend + trend, 2)
    total = min(max(total, 0), 100)

    if total >= 85: label = 'EXCELLENT'
    elif total >= 70: label = 'GOOD'
    elif total >= 50: label = 'AVERAGE'
    elif total >= 35: label = 'WEAK'
    else: label = 'POOR'

    scores.append({
        'symbol': symbol,
        'overall_score': total,
        'profitability_score': prof,
        'growth_score': growth,
        'leverage_score': leverage,
        'cashflow_score': cashflow,
        'dividend_score': dividend,
        'trend_score': trend,
        'health_label': label,
        'computed_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    })

df_scores = pd.DataFrame(scores)
print(df_scores[['symbol','overall_score','health_label']].sort_values('overall_score', ascending=False).head(10))
print(f"\nLabel distribution:\n{df_scores['health_label'].value_counts()}")

# Save to PostgreSQL
from psycopg2.extras import execute_values
with conn.cursor() as cur:
    cur.execute("DROP TABLE IF EXISTS fact_ml_scores CASCADE")
    cur.execute("""
        CREATE TABLE fact_ml_scores (
            symbol TEXT, overall_score FLOAT,
            profitability_score FLOAT, growth_score FLOAT,
            leverage_score FLOAT, cashflow_score FLOAT,
            dividend_score FLOAT, trend_score FLOAT,
            health_label TEXT, computed_at TEXT
        )
    """)
    rows = [tuple(r) for r in df_scores.itertuples(index=False)]
    execute_values(cur, "INSERT INTO fact_ml_scores VALUES %s", rows)
conn.commit()
conn.close()
print("\n✓ ML scores saved to fact_ml_scores table")
print("=== Health Scoring Complete! ===")
