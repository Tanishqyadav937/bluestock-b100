import psycopg2
from psycopg2.extras import execute_values

conn = psycopg2.connect(host='localhost', port=5432, dbname='bluestock_dw', user='tanishqyadav')

SECTORS = {
    'ABB': 'Capital Goods', 'ADANIENSOL': 'Power', 'ADANIENT': 'Diversified',
    'ADANIGREEN': 'Power', 'ADANIPORTS': 'Infrastructure', 'ADANIPOWER': 'Power',
    'APOLLOHOSP': 'Healthcare', 'ASIANPAINT': 'Consumer', 'AXISBANK': 'Banking',
    'BAJAJ-AUTO': 'Auto', 'BAJAJFINSV': 'Finance', 'BAJFINANCE': 'Finance',
    'BHARTIARTL': 'Telecom', 'BPCL': 'Oil & Gas', 'BRITANNIA': 'FMCG',
    'CIPLA': 'Pharma', 'COALINDIA': 'Mining', 'DIVISLAB': 'Pharma',
    'DRREDDY': 'Pharma', 'EICHERMOT': 'Auto', 'GRASIM': 'Diversified',
    'HCLTECH': 'IT', 'HDFCBANK': 'Banking', 'HDFCLIFE': 'Insurance',
    'HEROMOTOCO': 'Auto', 'HINDALCO': 'Metals', 'HINDUNILVR': 'FMCG',
    'ICICIBANK': 'Banking', 'INDUSINDBK': 'Banking', 'INFY': 'IT',
    'ITC': 'FMCG', 'JSWSTEEL': 'Metals', 'KOTAKBANK': 'Banking',
    'LT': 'Capital Goods', 'LTIM': 'IT', 'LTIMINDTREE': 'IT',
    'M&M': 'Auto', 'MARUTI': 'Auto', 'NESTLEIND': 'FMCG',
    'NTPC': 'Power', 'ONGC': 'Oil & Gas', 'POWERGRID': 'Power',
    'RELIANCE': 'Oil & Gas', 'SBILIFE': 'Insurance', 'SBIN': 'Banking',
    'SUNPHARMA': 'Pharma', 'TATACONSUM': 'FMCG', 'TATAMOTORS': 'Auto',
    'TATASTEEL': 'Metals', 'TCS': 'IT', 'TECHM': 'IT',
    'TITAN': 'Consumer', 'TRENT': 'Retail', 'ULTRACEMCO': 'Cement',
    'UPL': 'Chemicals', 'WIPRO': 'IT', 'ZOMATO': 'Technology',
    'IRCTC': 'Infrastructure', 'MOTHERSON': 'Auto', 'HAVELLS': 'Capital Goods',
    'MUTHOOTFIN': 'Finance', 'PIDILITIND': 'Chemicals', 'GODREJCP': 'FMCG',
    'DABUR': 'FMCG', 'MARICO': 'FMCG', 'COLPAL': 'FMCG',
    'BANDHANBNK': 'Banking', 'FEDERALBNK': 'Banking', 'IDFCFIRSTB': 'Banking',
    'AUBANK': 'Banking', 'CHOLAFIN': 'Finance', 'SHRIRAMFIN': 'Finance',
    'ICICIGI': 'Insurance', 'NAUKRI': 'Technology', 'PAYTM': 'Technology',
    'DMART': 'Retail', 'BERGEPAINT': 'Consumer', 'SIEMENS': 'Capital Goods',
    'ATGL': 'Oil & Gas', 'CGPOWER': 'Capital Goods', 'TIINDIA': 'Auto',
    'PERSISTENT': 'IT', 'COFORGE': 'IT', 'MPHASIS': 'IT',
    'OFSS': 'IT', 'KPITTECH': 'IT', 'TATAELXSI': 'IT',
    'DIXON': 'Technology', 'KAYNES': 'Technology', 'JYOTHYLAB': 'FMCG',
    'GLAND': 'Pharma', 'LALPATHLAB': 'Healthcare', 'METROPOLIS': 'Healthcare',
    'APOLLOTYRE': 'Auto', 'BALKRISIND': 'Auto', 'CUMMINSIND': 'Capital Goods',
    'AUROPHARMA': 'Pharma', 'TORNTPHARM': 'Pharma', 'ALKEM': 'Pharma',
}

with conn.cursor() as cur:
    for symbol, sector in SECTORS.items():
        cur.execute("UPDATE dim_company SET sector = %s WHERE symbol = %s", (sector, symbol))
    
    # Create dim_sector
    cur.execute("DROP TABLE IF EXISTS dim_sector")
    cur.execute("CREATE TABLE dim_sector (sector_name TEXT PRIMARY KEY, description TEXT)")
    sectors = list(set(SECTORS.values()))
    execute_values(cur, "INSERT INTO dim_sector VALUES %s", [(s, s) for s in sectors])
    
    # Create dim_year
    cur.execute("DROP TABLE IF EXISTS dim_year")
    cur.execute("""CREATE TABLE dim_year (
        year_id SERIAL PRIMARY KEY,
        year_label TEXT UNIQUE,
        fiscal_year INT,
        sort_order INT
    )""")
    cur.execute("SELECT DISTINCT year_label FROM fact_profit_loss ORDER BY year_label")
    years = cur.fetchall()
    year_rows = []
    for i, (y,) in enumerate(years):
        fy = int(y.replace('Mar ', '')) if 'Mar' in y else 0
        year_rows.append((y, fy, i))
    execute_values(cur, "INSERT INTO dim_year (year_label, fiscal_year, sort_order) VALUES %s", year_rows)
    
    conn.commit()

print("✓ Sectors updated")
print("✓ dim_sector created")
print("✓ dim_year created")

with conn.cursor() as cur:
    cur.execute("SELECT sector, COUNT(*) FROM dim_company GROUP BY sector ORDER BY COUNT(*) DESC")
    for row in cur.fetchall():
        print(f"  {row[0]}: {row[1]} companies")

conn.close()
