# Multi-Asset ETF Explorer

A Streamlit app that visualizes weekly prices of seven funds since January 2011: VT, VOO, VEA, VWO, BSV, IAU, and NVDA. The data is read from an AWS S3 bucket at runtime.

Built for IE 6600 (Project 2).

## Data

- **Source:** Yahoo Finance, pulled with the `yfinance` library for a class project.
- **Frequency:** weekly closes (Friday, or the last trading day before a holiday), adjusted for dividends and splits.
- **Storage:** a single CSV uploaded to `s3://<bucket>/etf/etf_weekly.csv`.

## Project structure

- `pull_data.py`: one-time script that downloads the data and uploads it to S3.
- `app.py`: the Streamlit app. It reads the CSV from S3 and caches the result.
- `requirements.txt`: Python dependencies.



## Deployment (Render)

- **Build command:** `pip install -r requirements.txt`
- **Start command:** `streamlit run app.py --server.port $PORT --server.address 0.0.0.0`
- **Environment variables:** `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`, and `S3_BUCKET`. Set these in the Render dashboard, not in the code.

The free Render tier spins down after 15 minutes of inactivity, so the first load after a pause can take up to a minute.
