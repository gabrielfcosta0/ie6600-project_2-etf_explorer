import os

import boto3
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="ETF Explorer", layout="wide")

# Display names. The S3 file uses tickers; the app shows these labels everywhere.
LABELS = {
    "VT": "VT (Total Market)",
    "VOO": "VOO (US-S&P 500)",
    "VEA": "VEA (Developed Markets)",
    "VWO": "VWO (Emerging Markets)",
    "BSV": "BSV (Short-Term Bonds)",
    "IAU": "IAU (Gold)",
    "NVDA": "NVDA",
}
TICKER_BY_LABEL = {label: ticker for ticker, label in LABELS.items()}

# ISO-3 country codes highlighted on the map for each fund.
# Approximate: based on each fund's index country coverage, not live holdings.
US = {"USA"}
DEVELOPED_EX_US = {
    "AUS", "AUT", "BEL", "CAN", "DNK", "FIN", "FRA", "DEU", "HKG", "IRL", "ISR",
    "ITA", "JPN", "NLD", "NZL", "NOR", "PRT", "SGP", "ESP", "SWE", "CHE", "GBR",
}
EMERGING = {
    "ARE", "BRA", "CHL", "CHN", "COL", "CZE", "EGY", "GRC", "HUN", "IDN", "IND",
    "KOR", "KWT", "MYS", "MEX", "PER", "PHL", "POL", "QAT", "SAU", "THA", "TUR",
    "TWN", "ZAF",
}
COUNTRIES = {
    "VT": US | DEVELOPED_EX_US | EMERGING,
    "VOO": US,
    "VEA": DEVELOPED_EX_US,
    "VWO": EMERGING,
    "BSV": US,
}


@st.cache_data(ttl=3600)
def load_prices():
    # Credentials come from environment variables on Render,
    # or from ~/.aws/credentials when running locally.
    s3 = boto3.client("s3")
    obj = s3.get_object(Bucket=os.environ["S3_BUCKET"], Key="etf/etf_weekly.csv")
    df = pd.read_csv(obj["Body"], index_col="date", parse_dates=True)
    return df.rename(columns=LABELS)


df = load_prices()

# Sidebar controls. NVDA is off by default and can be added here.
st.sidebar.header("Controls")
DEFAULT_FUNDS = [LABELS[t] for t in LABELS if t != "NVDA"]
funds = st.sidebar.multiselect("Funds", list(LABELS.values()), default=DEFAULT_FUNDS)
if not funds:
    st.warning("Select at least one fund.")
    st.stop()

min_date, max_date = df.index.min().to_pydatetime(), df.index.max().to_pydatetime()
start, end = st.sidebar.slider("Date range", min_date, max_date, (min_date, max_date))

# Filtered data
sub = df.loc[start:end, funds]
sub_ret = sub.pct_change().dropna()

st.title("Multi-Asset ETF Explorer: Diversification Across Asset Classes")
st.markdown(
    "Weekly closing prices since January 2011, adjusted for dividends and splits. "
    "TODO: add an introduction explaining what the app shows and why it matters."
)

tab_growth, tab_risk, tab_years, tab_map = st.tabs(
    ["Growth of $10,000", "Risk vs. return", "Calendar-year returns", "World map"]
)

with tab_growth:
    growth = sub / sub.iloc[0] * 10_000
    fig = px.line(growth, labels={"value": "Value ($)", "date": ""})
    st.plotly_chart(fig, use_container_width=True)

with tab_risk:
    n = len(sub_ret)
    ann_return = (1 + sub_ret).prod() ** (52 / n) - 1
    ann_vol = sub_ret.std() * np.sqrt(52)
    summary = pd.DataFrame({"Annualized return": ann_return, "Annualized volatility": ann_vol})
    fig = px.scatter(
        summary,
        x="Annualized volatility",
        y="Annualized return",
        text=summary.index,
        color=summary.index,
    )
    fig.update_traces(textposition="top center")
    fig.update_layout(showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

with tab_years:
    yearly = sub_ret.groupby(sub_ret.index.year).apply(lambda x: (1 + x).prod() - 1)
    yearly.index.name = "year"
    long = yearly.reset_index().melt(id_vars="year", var_name="fund", value_name="return")
    fig = px.bar(
        long,
        x="year",
        y="return",
        color="fund",
        barmode="group",
        labels={"return": "Return"},
    )
    st.plotly_chart(fig, use_container_width=True)

with tab_map:
    # Only funds that have a country breakdown, and are currently selected
    map_choices = [label for label in funds if TICKER_BY_LABEL[label] in COUNTRIES]
    if not map_choices:
        st.info("Select VT, VOO, VEA, VWO, or BSV in the sidebar to see its country exposure.")
    else:
        choice = st.selectbox("Fund to highlight", map_choices)
        held = sorted(COUNTRIES[TICKER_BY_LABEL[choice]])
        map_df = pd.DataFrame({"iso": held, "status": "Included in fund"})
        fig = px.choropleth(
            map_df,
            locations="iso",
            locationmode="ISO-3",
            color="status",
            color_discrete_map={"Included in fund": "#1f4e79"},
            title=f"Countries in {choice}",
        )
        fig.update_geos(
            showframe=False,
            showcountries=True,
            countrycolor="#d0d0d0",
            projection_type="natural earth",
        )
        fig.update_layout(legend_title_text="", margin=dict(l=0, r=0, t=60, b=0))
        st.plotly_chart(fig, use_container_width=True)

st.markdown("---")
st.markdown("**Takeaway:** TODO: replace with what your charts show.")
