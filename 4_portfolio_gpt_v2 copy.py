import pandas as pd
import numpy as np
import os
import sys

# =========================
# CONFIGURATION
# =========================
DATA_DIR = "indices_data_gpt"
OUT_DIR = "outputs"

#TOP_N = 3
TOP_N = 4
ROC_WEEKS = 52
INITIAL_CAPITAL = 1_000_00
MONTHLY_SIP = 5_000

EMA_FAST, EMA_MID, EMA_SLOW = 10, 20, 30
ADX_PERIOD = 14

os.makedirs(OUT_DIR, exist_ok=True)

# =========================
# HELPER FUNCTIONS
# =========================
def load_weekly(file):
    df = pd.read_csv(file)
    df['date'] = pd.to_datetime(df['date'])
    df.set_index('date', inplace=True)

    return df.resample('W-FRI').agg({
        'open': 'first',
        'high': 'max',
        'low': 'min',
        'close': 'last'
    }).dropna()

def compute_adx(df, period=14):
    high, low, close = df['high'], df['low'], df['close']

    plus_dm = high.diff()
    minus_dm = low.diff()

    plus_dm[plus_dm < 0] = 0
    minus_dm[minus_dm > 0] = 0

    tr = pd.concat([
        high - low,
        abs(high - close.shift()),
        abs(low - close.shift())
    ], axis=1).max(axis=1)

    atr = tr.rolling(period).mean()

    plus_di = 100 * plus_dm.rolling(period).mean() / atr
    minus_di = abs(100 * minus_dm.rolling(period).mean() / atr)

    dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di)
    adx = dx.rolling(period).mean()

    return adx

# =========================
# LOAD DATA & INDICATORS
# =========================
indices = {}

for file in os.listdir(DATA_DIR):
    if file.endswith(".csv"):
        name = file.replace(".csv", "")
        df = load_weekly(os.path.join(DATA_DIR, file))

        df['ema10'] = df['close'].ewm(span=EMA_FAST).mean()
        df['ema20'] = df['close'].ewm(span=EMA_MID).mean()
        df['ema30'] = df['close'].ewm(span=EMA_SLOW).mean()
        df['roc'] = df['close'] / df['close'].shift(ROC_WEEKS) - 1

        df['trend_ok'] = (
            (df['close'] > df['ema20']) &
            (df['ema10'] > df['ema20']) &
            (df['ema20'] > df['ema30'])
        )

        df['adx'] = compute_adx(df)

        indices[name] = df

print("Loaded indices:", list(indices.keys()))

# =========================
# BENCHMARK AUTO-DETECTION
# =========================
benchmark_candidates = ['NIFTY50', 'NIFTY_50', 'NIFTY', 'NIFTY 50']
benchmark = next((b for b in benchmark_candidates if b in indices), None)

# =========================
# BACKTEST ENGINE
# =========================
dates = list(indices.values())[0].index

capital = INITIAL_CAPITAL
portfolio = {}
prev_portfolio = set()

equity_curve = []
rebalance_log = []
trade_log = []
strength_history = []

sip_cash = 0

for i, dt in enumerate(dates):
    snapshot = []

    for name, df in indices.items():
        if dt not in df.index:
            continue
        r = df.loc[dt]
        snapshot.append({
            'index': name,
            'close': r['close'],
            'roc': r['roc'],
            'trend_ok': r['trend_ok']
        })

    snap = pd.DataFrame(snapshot).dropna()
    if snap.empty:
        continue

    snap['rank'] = snap['roc'].rank(ascending=False)

    # =========================
    # MARKET REGIME
    # =========================
    cash_regime = (1 - snap['trend_ok'].mean()) > 0.6

    if benchmark and dt in indices[benchmark].index:
        sideways = indices[benchmark].loc[dt]['adx'] < 15
    else:
        sideways = False

    # =========================
    # MONTHLY SIP
    # =========================
    if i > 0 and dt.month != dates[i - 1].month:
        if not cash_regime and not sideways:
            sip_cash += MONTHLY_SIP

    # =========================
    # PORTFOLIO SELECTION
    # =========================
    new_portfolio = {}

    if not cash_regime and not sideways:
        eligible = snap[snap['trend_ok']]
        top = eligible.nsmallest(TOP_N, 'rank')

        if not top.empty:
            weight = 1 / len(top)
            for _, row in top.iterrows():
                new_portfolio[row['index']] = weight

    # =========================
    # TRADE LOGGING
    # =========================
    for idx in prev_portfolio - set(new_portfolio):
        trade_log.append([dt, idx, 'EXIT'])

    for idx in set(new_portfolio) - prev_portfolio:
        trade_log.append([dt, idx, 'ENTRY'])

    # =========================
    # STRENGTH SNAPSHOT
    # =========================
    snap['ema10'] = snap['index'].map(lambda x: indices[x].loc[dt]['ema10'])
    snap['ema20'] = snap['index'].map(lambda x: indices[x].loc[dt]['ema20'])
    snap['ema30'] = snap['index'].map(lambda x: indices[x].loc[dt]['ema30'])
    snap['adx'] = snap['index'].map(lambda x: indices[x].loc[dt]['adx'])

    snap['status'] = 'IGNORE'

    if not cash_regime and not sideways:
        for idx in new_portfolio:
            snap.loc[snap['index'] == idx, 'status'] = (
                'HOLD' if idx in prev_portfolio else 'ADD'
            )

    for idx in prev_portfolio - set(new_portfolio):
        snap.loc[snap['index'] == idx, 'status'] = 'EXIT'

    snap['date'] = dt
    strength_history.append(snap)

    # =========================
    # EQUITY UPDATE
    # =========================
    weekly_ret = 0

    for idx, w in new_portfolio.items():
        df = indices[idx]
        prev_close = df.shift(1).loc[dt]['close']
        curr_close = df.loc[dt]['close']
        weekly_ret += w * (curr_close / prev_close - 1)

    capital *= (1 + weekly_ret)
    capital += sip_cash
    sip_cash = 0

    equity_curve.append([dt, capital])
    rebalance_log.append([dt, list(new_portfolio.keys()), capital])

    prev_portfolio = set(new_portfolio)
    portfolio = new_portfolio

# =========================
# OUTPUT FILES
# =========================
equity_df = pd.DataFrame(equity_curve, columns=['date', 'equity'])
equity_df.to_csv(f"{OUT_DIR}/equity_curve.csv", index=False)

rebalance_df = pd.DataFrame(
    rebalance_log, columns=['date', 'portfolio', 'equity']
)
rebalance_df.to_csv(f"{OUT_DIR}/weekly_rebalance.csv", index=False)

trade_df = pd.DataFrame(trade_log, columns=['date', 'index', 'action'])
trade_df.to_csv(f"{OUT_DIR}/trades.csv", index=False)

strength_df = pd.concat(strength_history).sort_values(['date', 'rank'])
strength_df.to_csv(f"{OUT_DIR}/index_strength_history.csv", index=False)

strength_df[strength_df['date'] == strength_df['date'].max()] \
    .to_csv(f"{OUT_DIR}/index_strength_snapshot.csv", index=False)

# =========================
# CAGR
# =========================
years = (equity_df['date'].iloc[-1] -
         equity_df['date'].iloc[0]).days / 365.25

cagr = (equity_df['equity'].iloc[-1] /
        equity_df['equity'].iloc[0]) ** (1 / years) - 1

print("\n==============================")
print(f"Final Capital : ₹{equity_df['equity'].iloc[-1]:,.0f}")
print(f"CAGR          : {cagr * 100:.2f}%")
print("==============================")
