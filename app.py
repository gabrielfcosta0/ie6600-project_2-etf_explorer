import os
import boto3
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="ETF Explorer", layout="wide")


@st.cache_data(ttl=3600)
def load_prices():
    # Credentials come from environment variables on Render,
    # or from ~/.aws/credentials when running locally.
    s3 = boto3.client("s3")
    obj = s3.get_object(Bucket=os.environ["S3_BUCKET"], Key="etf/etf_weekly.csv")
    return pd.read_csv(obj["Body"], index_col="date", parse_dates=True)


df = load_prices()

# Sidebar controls
st.sidebar.header("Controls")
funds = st.sidebar.multiselect("Funds", df.columns.tolist(), default=df.columns.tolist())
if not funds:
    st.warning("Select at least one fund.")
    st.stop()

min_date, max_date = df.index.min().to_pydatetime(), df.index.max().to_pydatetime()
start, end = st.sidebar.slider("Date range", min_date, max_date, (min_date, max_date))
window = st.sidebar.select_slider("Correlation window (weeks)", options=[26, 52, 104, 156], value=52)

# Filtered data
sub = df.loc[start:end, funds]
sub_ret = sub.pct_change().dropna()

st.title("Multi-Asset ETF Explorer: Diversification Across Asset Classes")
st.markdown("Weekly closing prices since January 2011, adjusted for dividends and splits.")

tab_growth, tab_risk, tab_corr, tab_years = st.tabs(
    ["Growth of $10,000", "Risk vs. return", "Correlation", "Calendar-year returns"]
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

with tab_corr:
    corr = sub_ret.tail(window).corr()
    fig = px.imshow(corr, zmin=-1, zmax=1, color_continuous_scale="RdBu_r", text_auto=".2f")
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

st.markdown("---")
st.markdown("**Takeaway:** TODO: replace with what your charts show.")
