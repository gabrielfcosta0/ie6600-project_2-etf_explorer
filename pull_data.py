"""
One-time script: downloads weekly ETF prices with yfinance,
saves a CSV, and uploads it to S3.

Run locally, not on Render. Credentials come from ~/.aws/credentials
(set with `aws configure`) or from AWS environment variables.
Set the bucket name first:
    export S3_BUCKET=your-bucket-name
"""

import os
import time

import boto3
import pandas as pd
import yfinance as yf

TICKERS = [
    "VT", "VOO", "VEA", "VWO", "BSV", "IAU", "NVDA",
    # Canadian-listed funds (priced in CAD, converted to USD below)
    "VFV.TO", "VDU.TO", "XEMC.TO", "XEC.TO", "ZGLD.TO", "XEQT.TO", "XWD.TO",
]
CAD_FUNDS = ["VFV", "VDU", "XEMC", "XEC", "ZGLD", "XEQT", "XWD"]
START = "2011-01-01"
LOCAL_FILE = "etf_weekly.csv"
# Funds that start late (e.g. ZGLD in 2024) are allowed to be shorter
MIN_WEEKS_EXPECTED = 100


def download_close(ticker, retries=3):
    """Download one ticker's adjusted closing prices, retrying if Yahoo returns nothing."""
    for attempt in range(1, retries + 1):
        raw = yf.download(ticker, start=START, auto_adjust=True, progress=False)
        if not raw.empty:
            close = raw["Close"]
            # Newer yfinance returns a DataFrame even for one ticker; take that column
            if isinstance(close, pd.DataFrame):
                close = close.iloc[:, 0]
            return close.rename(ticker.replace(".TO", ""))
        print(f"  {ticker}: no data on attempt {attempt}, retrying...")
        time.sleep(5 * attempt)
    raise RuntimeError(f"Yahoo returned no data for {ticker} after {retries} attempts.")


# Download one ticker at a time so one failed ticker can't silently leave its column empty
print("Downloading prices...")
prices = pd.concat([download_close(t) for t in TICKERS], axis=1)
for col in prices.columns:
    print(f"  {col}: {prices[col].count()} daily prices")

# Weekly snapshot using each week's last trading day
weekly = prices.resample("W-FRI").last()

# Convert the Canadian-listed funds from CAD to USD using the weekly exchange rate.
# "CAD=X" is the number of CAD per 1 USD, so dividing a CAD price by it gives a USD price.
print("Downloading CAD=X exchange rate...")
fx = download_close("CAD=X").resample("W-FRI").last().reindex(weekly.index, method="ffill")
for col in CAD_FUNDS:
    weekly[col] = weekly[col] / fx

# Keep weeks where at least one fund has a price. Newer funds show empty values
# before their first trading week instead of shortening the whole dataset.
weekly = weekly.dropna(how="all")
weekly.index.name = "date"

# Check every fund before uploading. A fund with almost no data means the download failed.
short = [c for c in weekly.columns if weekly[c].count() < MIN_WEEKS_EXPECTED]
if short:
    raise SystemExit(
        f"Not uploading. These funds have fewer than {MIN_WEEKS_EXPECTED} weeks of data: "
        + ", ".join(short)
        + ". Run the script again, and check your internet connection or Yahoo rate limits."
    )

weekly.to_csv(LOCAL_FILE)

s3 = boto3.client("s3")
s3.upload_file(LOCAL_FILE, os.environ["S3_BUCKET"], f"etf/{LOCAL_FILE}")
print(f"Uploaded {len(weekly)} weeks for {len(weekly.columns)} funds to s3://{os.environ['S3_BUCKET']}/etf/{LOCAL_FILE}")
