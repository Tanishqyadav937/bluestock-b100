import nbformat as nbf

def nb(cells):
    n = nbf.v4.new_notebook()
    n.cells = cells
    return n

def md(t): return nbf.v4.new_markdown_cell(t)
def code(t): return nbf.v4.new_code_cell(t)

DB = "host='localhost' port=5432 dbname='bluestock_dw' user='tanishqyadav'"

setup = f"""import psycopg2, pandas as pd, numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns, warnings
warnings.filterwarnings('ignore')
conn = psycopg2.connect("{DB}")
def r(q):
    with conn.cursor() as c:
        c.execute(q)
        return pd.DataFrame(c.fetchall(), columns=[d[0] for d in c.description])
print("Connected!")"""

# Notebook 2 - Financial Health Scoring
n2 = nb([
    md("# Notebook 2 - Financial Health Scoring Model\n**B100 Intelligence - Bluestock Fintech**"),
    code(setup),
    md("## 1. Load Data"),
    code("""pl = r("SELECT * FROM fact_profit_loss WHERE year_label != 'TTM'")
bs = r("SELECT * FROM fact_balance_sheet WHERE year_label != 'TTM'")
cf = r("SELECT * FROM fact_cash_flow WHERE year_label != 'TTM'")
co = r("SELECT * FROM dim_company")
for df in [pl,bs,cf,co]:
    for c in df.columns:
        if c not in ['symbol','year_label','health_label','company_name','sector']:
            df[c] = pd.to_numeric(df[c], errors='coerce')
print(f"Loaded: {len(co)} companies, {len(pl)} P&L rows, {len(bs)} BS rows, {len(cf)} CF rows")"""),
    md("## 2. Compute Metrics"),
    code("""pl_latest = pl.sort_values('year_label').groupby('symbol').last().reset_index()
bs_latest = bs.sort_values('year_label').groupby('symbol').last().reset_index()
cf_latest = cf.sort_values('year_label').groupby('symbol').last().reset_index()

df = pl_latest[['symbol','opm_pct','net_profit_margin_pct']].copy()
df = df.merge(bs_latest[['symbol','debt_to_equity']], on='symbol', how='left')
df = df.merge(cf_latest[['symbol','free_cash_flow']], on='symbol', how='left')
df = df.merge(co[['symbol','roe_pct','sector']], on='symbol', how='left')
for c in df.columns:
    if c not in ['symbol','sector']:
        df[c] = pd.to_numeric(df[c], errors='coerce')
print(df.describe())"""),
    md("## 3. Apply Scoring"),
    code("""def score(v, low, mid, high, reverse=False):
    if pd.isna(v): return 5
    if reverse:
        if v <= low: return 20
        elif v <= mid: return 14
        elif v <= high: return 8
        else: return 2
    else:
        if v >= high: return 20
        elif v >= mid: return 14
        elif v >= low: return 8
        else: return 2

df['s_roe'] = df['roe_pct'].apply(lambda x: score(x,10,15,20))
df['s_opm'] = df['opm_pct'].apply(lambda x: score(x,10,15,20))
df['s_dte'] = df['debt_to_equity'].apply(lambda x: score(x,0.5,1.0,2.0,reverse=True))
df['s_fcf'] = df['free_cash_flow'].apply(lambda x: score(x,0,500,2000))
df['total_score'] = df[['s_roe','s_opm','s_dte','s_fcf']].sum(axis=1)
df['health_label'] = pd.cut(df['total_score'], bins=[0,35,50,70,85,100],
                             labels=['Poor','Weak','Average','Good','Excellent'])
print(df['health_label'].value_counts())
print(df.nlargest(5,'total_score')[['symbol','total_score','health_label']])"""),
    md("## 4. Score Distribution"),
    code("""fig, axes = plt.subplots(1,2,figsize=(14,5))
axes[0].hist(df['total_score'].dropna(), bins=20, color='steelblue', edgecolor='white')
axes[0].set_title('Health Score Distribution'); axes[0].set_xlabel('Score')
df['health_label'].value_counts().plot(kind='bar', ax=axes[1], color=['#2ecc71','#27ae60','#f39c12','#e74c3c','#c0392b'])
axes[1].set_title('Health Label Counts'); axes[1].tick_params(axis='x',rotation=0)
plt.tight_layout(); plt.savefig('data/clean/health_score_dist.png',dpi=150,bbox_inches='tight')
plt.show(); print("Chart saved!")"""),
    md("## 5. Sensitivity Analysis"),
    code("""weights = {'s_roe':[0.1,0.2,0.3],'s_opm':[0.1,0.2,0.3],'s_dte':[0.1,0.2,0.3],'s_fcf':[0.1,0.2,0.3]}
results = []
for w1 in [15,20,25]:
    for w2 in [15,20,25]:
        s = df['s_roe']*w1/20 + df['s_opm']*w2/20 + df['s_dte']*20/20 + df['s_fcf']*20/20
        results.append({'w_roe':w1,'w_opm':w2,'top_company':df.loc[s.idxmax(),'symbol'],'max_score':s.max()})
sens = pd.DataFrame(results)
print("Sensitivity analysis (varying ROE and OPM weights):")
print(sens.to_string(index=False))
conn.close()
print("Scoring complete!")"""),
])

# Notebook 3 - Anomaly Detection
n3 = nb([
    md("# Notebook 3 - Anomaly Detection\n**B100 Intelligence - Bluestock Fintech**"),
    code(setup),
    md("## 1. Load & Prepare Data"),
    code("""pl = r("SELECT * FROM fact_profit_loss WHERE year_label != 'TTM'")
bs = r("SELECT * FROM fact_balance_sheet WHERE year_label != 'TTM'")
for df in [pl,bs]:
    for c in df.columns:
        if c not in ['symbol','year_label']:
            df[c] = pd.to_numeric(df[c], errors='coerce')
print(f"P&L: {pl.shape}, Balance Sheet: {bs.shape}")"""),
    md("## 2. Z-Score Anomaly Detection"),
    code("""from scipy import stats
def detect_zscore(df, cols, threshold=3):
    results = []
    for sym, grp in df.groupby('symbol'):
        for col in cols:
            vals = grp[col].dropna()
            if len(vals) < 3: continue
            z = np.abs(stats.zscore(vals))
            anomalies = grp.loc[vals.index[z > threshold], ['symbol','year_label',col]]
            if not anomalies.empty:
                anomalies['metric'] = col
                anomalies['z_score'] = z[z > threshold].values
                results.append(anomalies)
    return pd.concat(results, ignore_index=True) if results else pd.DataFrame()

pl_anomalies = detect_zscore(pl, ['sales','net_profit','operating_profit'])
print(f"P&L anomalies detected: {len(pl_anomalies)}")
print(pl_anomalies.nlargest(10,'z_score')[['symbol','year_label','metric','z_score']])"""),
    md("## 3. Isolation Forest"),
    code("""from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

feat_cols = ['sales','net_profit','opm_pct','interest']
pl_feat = pl.dropna(subset=feat_cols)[['symbol','year_label']+feat_cols].copy()
scaler = StandardScaler()
X = scaler.fit_transform(pl_feat[feat_cols])
iso = IsolationForest(contamination=0.05, random_state=42)
pl_feat['anomaly_flag'] = iso.fit_predict(X)
iso_anomalies = pl_feat[pl_feat['anomaly_flag']==-1]
print(f"Isolation Forest detected {len(iso_anomalies)} anomalies")
print(iso_anomalies.nlargest(10,'sales')[['symbol','year_label','sales','net_profit']])"""),
    md("## 4. Visualize Anomalies"),
    code("""fig, ax = plt.subplots(figsize=(12,6))
normal = pl_feat[pl_feat['anomaly_flag']==1]
anomal = pl_feat[pl_feat['anomaly_flag']==-1]
ax.scatter(normal['sales'], normal['net_profit'], c='steelblue', alpha=0.5, s=30, label='Normal')
ax.scatter(anomal['sales'], anomal['net_profit'], c='red', alpha=0.8, s=60, label='Anomaly', marker='x')
ax.set_xlabel('Sales'); ax.set_ylabel('Net Profit')
ax.set_title('Anomaly Detection: Sales vs Net Profit')
ax.legend(); plt.tight_layout()
plt.savefig('data/clean/anomaly_detection.png',dpi=150,bbox_inches='tight')
plt.show()
conn.close()
print("Anomaly detection complete!")"""),
])

# Notebook 4 - Sector Clustering
n4 = nb([
    md("# Notebook 4 - Sector Clustering\n**B100 Intelligence - Bluestock Fintech**"),
    code(setup),
    md("## 1. Feature Engineering"),
    code("""from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA

pl = r("SELECT * FROM fact_profit_loss WHERE year_label != 'TTM'")
bs = r("SELECT * FROM fact_balance_sheet WHERE year_label != 'TTM'")
cf = r("SELECT * FROM fact_cash_flow WHERE year_label != 'TTM'")
co = r("SELECT symbol, sector FROM dim_company")
for df in [pl,bs,cf]:
    for c in df.columns:
        if c not in ['symbol','year_label']:
            df[c] = pd.to_numeric(df[c], errors='coerce')

pl_avg = pl.groupby('symbol').agg({'opm_pct':'mean','net_profit_margin_pct':'mean','eps':'mean'}).reset_index()
bs_avg = bs.groupby('symbol').agg({'debt_to_equity':'mean'}).reset_index()
cf_avg = cf.groupby('symbol').agg({'free_cash_flow':'mean'}).reset_index()
features = pl_avg.merge(bs_avg,on='symbol').merge(cf_avg,on='symbol').merge(co,on='symbol')
features = features.dropna()
print(f"Feature matrix: {features.shape}")
print(features.head())"""),
    md("## 2. K-Means Clustering"),
    code("""feat_cols = ['opm_pct','net_profit_margin_pct','debt_to_equity','free_cash_flow']
X = features[feat_cols].copy()
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

# Elbow method
inertias = []
for k in range(2,8):
    km = KMeans(n_clusters=k, random_state=42, n_init=10)
    km.fit(X_scaled)
    inertias.append(km.inertia_)

plt.figure(figsize=(8,4))
plt.plot(range(2,8), inertias, 'bo-')
plt.xlabel('K'); plt.ylabel('Inertia')
plt.title('Elbow Method - Optimal K')
plt.tight_layout(); plt.savefig('data/clean/elbow_method.png',dpi=150,bbox_inches='tight')
plt.show()

# Use K=5
km = KMeans(n_clusters=5, random_state=42, n_init=10)
features['cluster'] = km.fit_predict(X_scaled)
print(features['cluster'].value_counts())"""),
    md("## 3. PCA Visualization"),
    code("""pca = PCA(n_components=2)
X_pca = pca.fit_transform(X_scaled)
features['pca1'] = X_pca[:,0]
features['pca2'] = X_pca[:,1]

plt.figure(figsize=(12,8))
colors = ['#e74c3c','#2ecc71','#3498db','#f39c12','#9b59b6']
for cluster in range(5):
    mask = features['cluster']==cluster
    plt.scatter(features.loc[mask,'pca1'], features.loc[mask,'pca2'],
                c=colors[cluster], s=100, alpha=0.7, label=f'Cluster {cluster}')
    for _,row in features[mask].iterrows():
        plt.annotate(row['symbol'],(row['pca1'],row['pca2']),fontsize=6,alpha=0.6)
plt.xlabel('PC1'); plt.ylabel('PC2')
plt.title('Company Clusters (PCA 2D)')
plt.legend(); plt.tight_layout()
plt.savefig('data/clean/sector_clusters.png',dpi=150,bbox_inches='tight')
plt.show()

# Cluster labels
cluster_summary = features.groupby('cluster')[feat_cols].mean()
print(cluster_summary.round(2))
conn.close()
print("Clustering complete!")"""),
])

# Notebook 5 - Peer Comparison
n5 = nb([
    md("# Notebook 5 - Peer Comparison Engine\n**B100 Intelligence - Bluestock Fintech**"),
    code(setup),
    md("## 1. Build Feature Matrix"),
    code("""from sklearn.preprocessing import StandardScaler
from sklearn.metrics.pairwise import cosine_similarity

pl = r("SELECT * FROM fact_profit_loss WHERE year_label != 'TTM'")
bs = r("SELECT * FROM fact_balance_sheet WHERE year_label != 'TTM'")
cf = r("SELECT * FROM fact_cash_flow WHERE year_label != 'TTM'")
co = r("SELECT symbol, company_name, sector FROM dim_company")
for df in [pl,bs,cf]:
    for c in df.columns:
        if c not in ['symbol','year_label']:
            df[c] = pd.to_numeric(df[c], errors='coerce')

pl_avg = pl.groupby('symbol').agg({'opm_pct':'mean','net_profit_margin_pct':'mean','eps':'mean','sales':'mean'}).reset_index()
bs_avg = bs.groupby('symbol').agg({'debt_to_equity':'mean','total_assets':'mean'}).reset_index()
cf_avg = cf.groupby('symbol').agg({'free_cash_flow':'mean'}).reset_index()
features = pl_avg.merge(bs_avg,on='symbol').merge(cf_avg,on='symbol').merge(co,on='symbol').dropna()
print(f"Feature matrix: {features.shape}")"""),
    md("## 2. Compute Cosine Similarity"),
    code("""feat_cols = ['opm_pct','net_profit_margin_pct','debt_to_equity','free_cash_flow','sales']
X = StandardScaler().fit_transform(features[feat_cols])
sim_matrix = cosine_similarity(X)
sim_df = pd.DataFrame(sim_matrix, index=features['symbol'], columns=features['symbol'])

def get_peers(symbol, n=5):
    if symbol not in sim_df.index:
        return []
    row = sim_df.loc[symbol].drop(symbol).sort_values(ascending=False)
    return list(row.head(n).index)

# Test known companies
for sym in ['INFY','TCS','HDFCBANK','RELIANCE','NESTLEIND']:
    if sym in features['symbol'].values:
        peers = get_peers(sym)
        print(f"{sym} peers: {peers}")"""),
    md("## 3. Export Peer Mapping"),
    code("""peer_map = []
for sym in features['symbol']:
    for peer in get_peers(sym, 5):
        peer_map.append({'symbol': sym, 'peer_symbol': peer,
                         'similarity': sim_df.loc[sym, peer]})
peer_df = pd.DataFrame(peer_map)
import os; os.makedirs('data', exist_ok=True)
peer_df.to_csv('data/peer_mapping.csv', index=False)
print(f"Peer mapping saved: {len(peer_df)} pairs")
print(peer_df.head(10))
conn.close()
print("Peer comparison complete!")"""),
])

# Notebook 6 - Trend Analysis
n6 = nb([
    md("# Notebook 6 - Trend Analysis & Forecasting\n**B100 Intelligence - Bluestock Fintech**"),
    code(setup),
    md("## 1. Load Sales Data"),
    code("""pl = r("SELECT * FROM fact_profit_loss WHERE year_label != 'TTM'")
for c in pl.columns:
    if c not in ['symbol','year_label']:
        pl[c] = pd.to_numeric(pl[c], errors='coerce')
pl['year'] = pl['year_label'].str.extract(r'(\\d{4})').astype(float)
pl = pl.dropna(subset=['year','sales'])
print(f"Loaded {len(pl)} rows, {pl['symbol'].nunique()} companies")"""),
    md("## 2. Linear Regression Trend Classification"),
    code("""trends = []
for sym, grp in pl.groupby('symbol'):
    grp = grp.sort_values('year').dropna(subset=['sales'])
    if len(grp) < 3: continue
    x = grp['year'].values
    y = grp['sales'].values
    coef = np.polyfit(x, y, 1)
    slope = coef[0]
    pct_change = slope / y.mean() * 100 if y.mean() != 0 else 0
    if pct_change > 5: trend = 'UP'
    elif pct_change < -2: trend = 'DOWN'
    else: trend = 'FLAT'
    trends.append({'symbol': sym, 'slope': slope, 'pct_annual_change': pct_change, 'trend': trend})
trend_df = pd.DataFrame(trends)
print(trend_df['trend'].value_counts())
print(trend_df.nlargest(10,'pct_annual_change')[['symbol','pct_annual_change','trend']])"""),
    md("## 3. Forecast Top 10 Companies"),
    code("""top10 = pl.groupby('symbol')['sales'].max().nlargest(10).index.tolist()
fig, axes = plt.subplots(2,5,figsize=(20,8))
axes = axes.flatten()
for i, sym in enumerate(top10):
    grp = pl[pl['symbol']==sym].sort_values('year')
    x = grp['year'].values
    y = grp['sales'].values
    coef = np.polyfit(x, y, 1)
    forecast_year = x[-1] + 1
    forecast_val = np.polyval(coef, forecast_year)
    axes[i].plot(x, y, 'bo-', markersize=4, label='Actual')
    axes[i].plot(forecast_year, forecast_val, 'r*', markersize=12, label=f'Forecast: {forecast_val:.0f}')
    axes[i].set_title(sym, fontsize=9)
    axes[i].tick_params(axis='x',rotation=45,labelsize=7)
    axes[i].legend(fontsize=6)
plt.suptitle('Revenue Forecast - Top 10 Companies\\n(Model estimate, not financial advice)', fontsize=12)
plt.tight_layout()
plt.savefig('data/clean/revenue_forecast.png',dpi=150,bbox_inches='tight')
plt.show()
trend_df.to_csv('data/trend_labels.csv', index=False)
conn.close()
print("Trend analysis complete! Forecasts saved.")
print("NOTE: These are model estimates only, not financial advice.")"""),
])

# Save all notebooks
notebooks = {
    'notebooks/02_financial_health_scoring.ipynb': n2,
    'notebooks/03_anomaly_detection.ipynb': n3,
    'notebooks/04_sector_clustering.ipynb': n4,
    'notebooks/05_peer_comparison_engine.ipynb': n5,
    'notebooks/06_trend_analysis_forecasting.ipynb': n6,
}
for path, nb_obj in notebooks.items():
    with open(path, 'w') as f:
        nbf.write(nb_obj, f)
    print(f"Created: {path}")
print("All 5 notebooks created!")
