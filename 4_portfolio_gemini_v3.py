import pandas as pd
import numpy as np
import os
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import datetime
import sys
import io

# =========================
# Create buffer to capture printed output
# =========================
buffer = io.StringIO()
sys.stdout = buffer

# -------------------------
# Create output directory
# -------------------------
output_dir = "gemini_output"
os.makedirs(output_dir, exist_ok=True)

# File name with today's date
today_str = datetime.now().strftime("%Y-%m-%d")
file_path = os.path.join(output_dir, f"{today_str}.txt")

# ==========================================
# 1. CONFIGURATION
# ==========================================
DATA_DIR = 'indices_data_gemini'
LOOKBACK_PERIOD = 26       # Momentum Lookback (Weeks)
EMA_FAST = 10              # Green Zone (Aggressive)
EMA_MED  = 20              # Yellow Zone (Mild Pullback)
EMA_SLOW = 30              # Red Line (Stop Loss)
TOP_N = 4                  # Number of holdings
REBALANCE_FREQ = 4         # Monthly
INITIAL_CAPITAL = 100000   
MONTHLY_SIP = 5000        

# ==========================================
# 2. DATA LOADING & PROCESSING
# ==========================================
data_frames = {}
file_list = [f for f in os.listdir(DATA_DIR) if f.endswith('.csv')]

if not file_list:
    print(f"Error: No CSV files found in '{DATA_DIR}'. Run downloader first.")
    exit()

print(f"Loading {len(file_list)} files...")

for file in file_list:
    path = os.path.join(DATA_DIR, file)
    try:
        df = pd.read_csv(path)
# --- NEW FIX: Normalize Headers ---
        # 1. Strip whitespace (removes accidental spaces like "Date ")
        # 2. Convert to Title Case ("date" -> "Date", "CLOSE" -> "Close")
        df.columns = [c.strip().title() for c in df.columns]
        # ----------------------------------

        # Check if required columns exist after normalization
        if 'Date' not in df.columns or 'Close' not in df.columns:
            print(f"Skipping {file}: Missing 'Date' or 'Close' column")
            continue

        df['Date'] = pd.to_datetime(df['Date'])
        df = df.sort_values('Date').set_index('Date')
        
        # Resample to Weekly
        df_weekly = df['Close'].resample('W-FRI').last().to_frame()
        
        # --- INDICATORS ---
        # Momentum is percentage change over lookback period * 100 for readability
        df_weekly['Momentum'] = df_weekly['Close'].pct_change(LOOKBACK_PERIOD) * 100
        df_weekly['EMA_Fast'] = df_weekly['Close'].ewm(span=EMA_FAST, adjust=False).mean()
        df_weekly['EMA_Med']  = df_weekly['Close'].ewm(span=EMA_MED, adjust=False).mean()
        df_weekly['EMA_Slow'] = df_weekly['Close'].ewm(span=EMA_SLOW, adjust=False).mean()
        
        asset_name = file.replace('.csv', '').replace('_', ' ').title()
        data_frames[asset_name] = df_weekly
        
    except Exception as e:
        print(f"Skipping {file}: {e}")

# ALIGN DATA
def get_aligned_df(col_name):
    combined = pd.DataFrame({name: df[col_name] for name, df in data_frames.items()})
    return combined.dropna(how='all')

closes = get_aligned_df('Close')
momentums = get_aligned_df('Momentum')
ema_fast = get_aligned_df('EMA_Fast')
ema_med  = get_aligned_df('EMA_Med')
ema_slow = get_aligned_df('EMA_Slow')

dates = closes.index
if len(dates) == 0:
    print("CRITICAL ERROR: No data found.")
    exit()

# Force alignment
momentums = momentums.reindex(dates)
ema_fast = ema_fast.reindex(dates)
ema_med = ema_med.reindex(dates)
ema_slow = ema_slow.reindex(dates)

# ==========================================
# 3. BACKTEST ENGINE
# ==========================================
cash = INITIAL_CAPITAL
portfolio = {asset: 0 for asset in data_frames.keys()} 
portfolio_history = []

print(f"Running backtest from {dates[0].date()} to {dates[-1].date()}...")

for i in range(len(dates)):
    current_date = dates[i]
    
    # SIP
    if i % REBALANCE_FREQ == 0 and i > 0:
        cash += MONTHLY_SIP

    # REBALANCE
    if i % REBALANCE_FREQ == 0:
        
        # A. RANKING
        current_mom = momentums.loc[current_date]
        ranked_assets = current_mom.dropna().sort_values(ascending=False).index.tolist()
        candidates = ranked_assets[:TOP_N]
        
        # B. CLASSIFY ZONES
        green_zone = []   
        yellow_zone = []  
        
        for asset in candidates:
            price = closes.loc[current_date, asset]
            ef = ema_fast.loc[current_date, asset]
            es = ema_slow.loc[current_date, asset]
            
            if pd.isna(price) or pd.isna(es): continue

            # Traffic Light Logic
            if price > es: # Above 30 EMA
                if price > ef:
                    green_zone.append(asset) 
                else:
                    yellow_zone.append(asset)
        
        # C. SELL LOGIC
        for asset in list(portfolio.keys()):
            if portfolio[asset] > 0:
                if pd.isna(closes.loc[current_date, asset]):
                    price_exit = closes.loc[:current_date, asset].iloc[-1]
                    cash += portfolio[asset] * price_exit
                    portfolio[asset] = 0
                    continue

                if asset not in green_zone and asset not in yellow_zone:
                    cash += portfolio[asset] * closes.loc[current_date, asset]
                    portfolio[asset] = 0

        # D. BUY LOGIC
        if len(green_zone) > 0:
            current_holdings_val = sum([portfolio[a] * closes.loc[current_date, a] for a in portfolio if not pd.isna(closes.loc[current_date, a])])
            total_equity = cash + current_holdings_val
            target_per_asset = total_equity / TOP_N
            
            for asset in green_zone:
                price = closes.loc[current_date, asset]
                current_val = portfolio[asset] * price
                deficit = target_per_asset - current_val
                
                if deficit > 0 and cash > 100: 
                    amount = min(deficit, cash)
                    portfolio[asset] += amount / price
                    cash -= amount

    # DAILY VALUE
    daily_val = cash
    for asset, shares in portfolio.items():
        if shares > 0:
            price = closes.loc[current_date, asset]
            if pd.isna(price): price = closes.loc[:current_date, asset].iloc[-1]
            daily_val += shares * price
    portfolio_history.append({'Date': current_date, 'Portfolio_Value': daily_val})

# ==========================================
# 4. REPORTING (FULL MARKET SCAN)
# ==========================================
results = pd.DataFrame(portfolio_history).set_index('Date')
final_val = results['Portfolio_Value'].iloc[-1]
total_invested = INITIAL_CAPITAL + (len(dates) // REBALANCE_FREQ) * MONTHLY_SIP
roi = ((final_val - total_invested) / total_invested) * 100

print("-" * 65)
print(f"BACKTEST PERFORMANCE")
print("-" * 65)
print(f"Initial Capital : ₹ {INITIAL_CAPITAL:,.2f}")
print(f"Total SIP Added : ₹ {(total_invested - INITIAL_CAPITAL):,.2f}")
print(f"Final Value     : ₹ {final_val:,.2f}")
print(f"Absolute Return : {roi:.2f} %")
print("-" * 65)

print("\n" + "="*155)
print(f"  CURRENT PORTFOLIO STATUS: {dates[-1].strftime('%d-%b-%Y')}")
print("  (Sorted by 26-Week ROC)")
print("="*155)

print(f"{'ASSET NAME':<22} | {'RANK':<4} | {'ROC(%)':<7} | {'PRICE':<8} | {'10-EMA':<8} | {'20-EMA':<8} | {'30-EMA':<8} | {'-> STATUS':<15} | {'TREND STRENGTH'}")
print("-" * 155)

current_mom = momentums.iloc[-1]
ranked_all = current_mom.dropna().sort_values(ascending=False).index 
top_5_assets = ranked_all[:5] # For plotting later

for rank, asset in enumerate(ranked_all, 1):
    price = closes.iloc[-1][asset]
    roc = current_mom[asset]
    ef = ema_fast.iloc[-1][asset]
    em = ema_med.iloc[-1][asset]
    es = ema_slow.iloc[-1][asset]
    
    if pd.isna(price): continue

    status = "RED (EXIT)"
    strength = "Downtrend"
    
    if price > es: 
        if price > ef:
            status = "GREEN (BUY)"
            strength = "Strong Momentum"
        elif price > em:
            status = "YELLOW (HOLD)"
            strength = "Mild Pullback"
        else:
            status = "AMBER (CAUTION)"
            strength = "Deep Correction"
    else:
        status = "RED (EXIT)"
        strength = "Trend Broken"

    print(f"{asset:<22} | {rank:<4} | {roc:<7.2f} | {price:<8.0f} | {ef:<8.0f} | {em:<8.0f} | {es:<8.0f} | -> {status:<15} | {strength}")

print("-" * 155)

# =========================
# RESTORE STDOUT
# =========================

sys.stdout = sys.__stdout__
# Write captured output to text file
with open(file_path, "w", encoding="utf-8") as f:
    f.write(buffer.getvalue())

buffer.close()

print("✅ Output successfully written to today.txt")

# ==========================================
# 5. VISUALIZATION (Portfolio + ROC Trends)
# ==========================================
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 10), sharex=True)

# Plot 1: Portfolio Equity Curve
ax1.plot(results.index, results['Portfolio_Value'], label='Portfolio Value', color='blue', linewidth=2)
ax1.set_title('Strategy Equity Curve')
ax1.set_ylabel('Value (INR)')
ax1.legend()
ax1.grid(True)

# Plot 2: ROC Trends of Current Top 5 Assets
# We plot the last 52 weeks (1 year) of history for clarity
last_year_date = dates[-52] if len(dates) > 52 else dates[0]

for asset in top_5_assets:
    # Extract last year's momentum data
    asset_mom = momentums[asset].loc[last_year_date:]
    ax2.plot(asset_mom.index, asset_mom, label=asset, linewidth=1.5)

ax2.set_title('Momentum Trend (ROC %) - Top 5 Current Leaders')
ax2.set_ylabel('26-Week ROC (%)')
ax2.axhline(0, color='black', linewidth=1, linestyle='--') # Zero line
ax2.legend()
ax2.grid(True)

plt.tight_layout()
plt.show()