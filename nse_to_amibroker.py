"""Export the NSEDATA4ME database (split/bonus adjusted) to AmiBroker CSV.

Save this file inside the NSEDATA4ME folder, then run it after sync.py:
    python nse_to_amibroker.py
    python nse_to_amibroker.py --start 2020-01-01 --sme
"""
import argparse
from pathlib import Path

from loader import load_data

OUT = Path(__file__).resolve().parent / "amibroker"
FORMAT = """$FORMAT Ticker, Date_YMD, Open, High, Low, Close, Volume
$SEPARATOR ,
$SKIPLINES 1
$AUTOADD 1
$CONT 1
$GROUP 255
"""

p = argparse.ArgumentParser()
p.add_argument("--start", default="2005-01-01")
p.add_argument("--sme", action="store_true", help="include SME stocks")
p.add_argument("--raw", action="store_true", help="unadjusted NSE prices")
a = p.parse_args()

df = load_data(start_date=a.start, include_sme=a.sme,
               adjusted=not a.raw)  # includes delisted
cols = ["symbol", "date", "open", "high", "low", "close", "volume"]
df = df[cols].sort_values(["symbol", "date"])
df["volume"] = df["volume"].round().astype("int64")

OUT.mkdir(exist_ok=True)
df.to_csv(OUT / ("nse_raw.csv" if a.raw else "nse_adjusted.csv"), index=False, date_format="%Y%m%d",
          float_format="%.2f")
(OUT / "nse_eod.format").write_text(FORMAT)
print(f"{len(df):,} rows, {df['symbol'].nunique():,} symbols, "
      f"up to {df['date'].max():%Y-%m-%d} -> {OUT}")
