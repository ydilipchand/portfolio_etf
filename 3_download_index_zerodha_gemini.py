import datetime as dt
import yfinance as yf
import pandas as pd
import os
from kiteconnect import KiteConnect
import json
# ==========================================
# EXPANDED LIST OF INDICES & PROXIES
# ==========================================
indices = {
    # --- BROAD MARKET INDICES ---
    # 'NIFTY_50' : '256265',
    # 'NIFTY_MIDCAP_100' : '256777'

'NIFTY_50' : '256265',
'NIFTY_MIDCAP_100' : '256777',
'NIFTY_BANK' : '260105',
'NIFTY_100' : '260617',
'NIFTY_COMMODITIES' : '257289',
'NIFTY_CONSUMPTION' : '257545',
'NIFTY_FIN_SERVICE' : '257801',
'NIFTY_REALTY' : '261129',
'NIFTY_INFRA' : '261385',
'NIFTY_ENERGY' : '261641',
'NIFTY_FMCG' : '261897',
'NIFTY_MNC' : '262153',
'NIFTY_PHARMA' : '262409',
'NIFTY_PSE' : '262665',
'NIFTY_PSU_BANK' : '262921',
'NIFTY_SERV_SECTOR' : '263177',
'NIFTY_AUTO' : '263433',
'NIFTY_METAL' : '263689',
'NIFTY_MEDIA' : '263945',
'NIFTY200_QUALTY30' : '265737',
'NIFTY_ALPHA_50' : '265993',
'NIFTY_MIDCAP_150' : '266249',
'NIFTY_SMLCAP_250' : '267273',
'NIFTY_NEXT_50' : '270857',
'NIFTY_PVT_BANK' : '271113',
'NIFTY_HEALTHCARE' : '288521',
'NIFTY_CONSR_DURBL' : '288777',
'NIFTY_OIL_AND_GAS' : '289033',
'NIFTY200MOMENTM30' : '290057',
'NIFTY200_VALUE_30' : '408841',
'NIFTY_FINSEREXBNK' : '410633',
'NIFTY_IND_DEFENCE' : '413961',
'NIFTY_IND_TOURISM' : '414217',
'NIFTY_CAPITAL_MKT' : '414473',
'NIFTY_CHEMICALS' : '420105',       # New addition
'GOLDBEES' : '3693569',
'HNGSNGBEES' : '4680705',
'MON100' : '5821185'
}

file_name = "data.json"
with open(file_name, "r") as file:
    data = json.load(file)

output_dir = 'indices_data_gemini'
if not os.path.exists(output_dir):
    os.makedirs(output_dir)

kite = KiteConnect(api_key=data["api_key"])
kite.set_access_token(data["accesstoken"])
st = dt.datetime.strptime("2024-12-01 15:15:00+05:30".replace("+05:30", ""),"%Y-%m-%d %H:%M:%S")
et = dt.date.today()

print(f"Downloading data for {len(indices)} indices...")

def download_ohlc(instrument):
    data = pd.DataFrame(kite.historical_data(instrument,st,et,"day"))
    data.set_index("date",inplace=True)
    return data

for name, ticker in indices.items():
    print(f"Fetching {name} ({ticker})...")
    try:
        # Download max available history
        #df = yf.download(ticker, period="max", progress=False)
        
        # # Handling Yahoo's multi-level columns (if present)
        # if isinstance(df.columns, pd.MultiIndex):
        #     # If columns are (Price, Ticker), we want to drop the Ticker level
        #     try:
        #         df = df.xs(ticker, axis=1, level=1)
        #     except:
        #         # Fallback if structure is different
        #         df.columns = df.columns.get_level_values(0)
                
        # Ensure we have a clean Date index and Close column
        ohlc=download_ohlc(ticker)
        ohlc=ohlc.reset_index()[['date', 'close']]
        ohlc['date'] = ohlc['date'].dt.date
        ohlc.set_index("date",inplace=True)

        safe_name = name.replace(' ', '_').lower()
        file_path = os.path.join(output_dir, f"{safe_name}.csv")
        #ohlc.to_csv(file_path, index=False)
        ohlc.to_csv(file_path)
        print(f"  -> Saved: {safe_name}.csv ({len(ohlc)} rows)")

    except Exception as e:
        print(f"  -> Failed to download {name}: {e}")

print("\nData download complete.")