"""
One-time script: downloads weekly ETF prices with yfinance,
saves a CSV, and uploads it to S3.

Run locally, not on Render. Credentials come from ~/.aws/credentials
(set with `aws configure`) or from AWS environment variables.
Set the bucket name first:
    export S3_BUCKET=your-bucket-name
"""

import os

import boto3
import yfinance as yf

TICKERS = ["VT", "VOO", "VEA", "VWO", "BSV", "IAU", "NVDA"]
START = "2011-01-01"
LOCAL_FILE = "etf_weekly.csv"

# Adjusted closes, so dividends and splits are reflected in returns
prices = yf.download(TICKERS, start=START, auto_adjust=True, progress=False)["Close"]

# Weekly snapshot using each week's last trading day
weekly = prices.resample("W-FRI").last()

# Keep only weeks where every fund has a price, so all series share the same dates
weekly = weekly.dropna(how="any")
weekly.index.name = "date"
weekly.to_csv(LOCAL_FILE)

s3 = boto3.client("s3")
s3.upload_file(LOCAL_FILE, os.environ["S3_BUCKET"], f"etf/{LOCAL_FILE}")
print(f"Uploaded {len(weekly)} weeks for {len(TICKERS)} funds to s3://{os.environ['S3_BUCKET']}/etf/{LOCAL_FILE}")
