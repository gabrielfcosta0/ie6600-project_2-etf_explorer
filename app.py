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

# Map color for each fund (the same color is used on the map and in the legend)
FUND_COLORS = {
    "VT": "#1f4e79",
    "VOO": "#2a9d8f",
    "VEA": "#e76f51",
    "VWO": "#8e44ad",
    "BSV": "#e9c46a",
}

# Country names for the legend (ISO-3 code -> name)
NAMES = {
    "USA": "United States", "AUS": "Australia", "AUT": "Austria", "BEL": "Belgium",
    "CAN": "Canada", "DNK": "Denmark", "FIN": "Finland", "FRA": "France",
    "DEU": "Germany", "HKG": "Hong Kong", "IRL": "Ireland", "ISR": "Israel",
    "ITA": "Italy", "JPN": "Japan", "NLD": "Netherlands", "NZL": "New Zealand",
    "NOR": "Norway", "PRT": "Portugal", "SGP": "Singapore", "ESP": "Spain",
    "SWE": "Sweden", "CHE": "Switzerland", "GBR": "United Kingdom", "KOR": "South Korea",
    "ARE": "United Arab Emirates", "BRA": "Brazil", "CHL": "Chile", "CHN": "China",
    "COL": "Colombia", "CZE": "Czech Republic", "EGY": "Egypt", "GRC": "Greece",
    "HUN": "Hungary", "IDN": "Indonesia", "IND": "India", "KWT": "Kuwait",
    "MYS": "Malaysia", "MEX": "Mexico", "PER": "Peru", "PHL": "Philippines",
    "POL": "Poland", "QAT": "Qatar", "SAU": "Saudi Arabia", "THA": "Thailand",
    "TUR": "Turkey", "TWN": "Taiwan", "ZAF": "South Africa", "LUX": "Luxembourg",
}

# Countries each fund holds (ISO-3), used to highlight the map.
# Approximate: based on each fund's index coverage.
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
    "VEA": DEVELOPED_EX_US | {"KOR"},
    "VWO": EMERGING,
    "BSV": US,
}

# Percent weight of each country in each fund (current snapshot, applied to all dates).
# Source: Vanguard fund factsheets, as of September 30, 2026. Each lists only the ten largest
# countries, so the rest appear as "Other / not listed". Equity weights are a share of common stock.
# BSV: the factsheet shows only "Foreign" at 5.0%, so the US is entered as 95.0% (100 minus 5.0).
WEIGHTS = {
    "VT": {"USA": 62.4, "JPN": 6.0, "TWN": 3.5, "GBR": 3.1, "CAN": 3.0,
           "CHN": 2.6, "KOR": 2.5, "CHE": 1.8, "FRA": 1.8, "DEU": 1.7},
    "VOO": {"USA": 100.0},
    "VEA": {"JPN": 21.9, "GBR": 11.1, "CAN": 10.8, "KOR": 9.2, "CHE": 6.6,
            "FRA": 6.6, "DEU": 6.2, "AUS": 5.6, "NLD": 4.0, "ESP": 2.9},
    "VWO": {"TWN": 35.1, "CHN": 26.0, "IND": 16.0, "BRA": 4.5, "ZAF": 3.6,
            "SAU": 3.0, "MEX": 1.9, "MYS": 1.7, "THA": 1.7, "ARE": 1.6},
    "BSV": {"USA": 95.0},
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
    fig.update_xaxes(tickformat=".1%", title="Annualized volatility")
    fig.update_yaxes(tickformat=".1%", title="Annualized return")
    st.plotly_chart(fig, use_container_width=True)

with tab_years:
    yearly = sub_ret.groupby(sub_ret.index.year).apply(lambda x: (1 + x).prod() - 1)
    yearly.index.name = "year"
    years = yearly.index.tolist()
    long = yearly.reset_index().melt(id_vars="year", var_name="fund", value_name="return")
    fig = px.bar(
        long,
        x="year",
        y="return",
        color="fund",
        barmode="group",
        labels={"return": "Return", "year": "Year"},
    )
    # Show about eight years at a time. Drag the slider below the chart to scroll sideways.
    visible = min(8, len(years))
    fig.update_xaxes(
        range=[years[-visible] - 0.5, years[-1] + 0.5],
        dtick=1,
        tickformat="d",
        rangeslider=dict(visible=True, thickness=0.08),
    )
    fig.update_yaxes(tickformat=".1%")
    fig.update_layout(dragmode="pan", height=500)
    st.plotly_chart(fig, use_container_width=True)

with tab_map:
    # Only selected funds that have a country breakdown
    map_choices = [label for label in funds if TICKER_BY_LABEL[label] in COUNTRIES]
    if not map_choices:
        st.info("Select VT, VOO, VEA, VWO, or BSV in the sidebar to see its country exposure.")
    else:
        choice = st.selectbox("Fund to highlight", map_choices)
        ticker = TICKER_BY_LABEL[choice]
        color = FUND_COLORS[ticker]
        countries = sorted(COUNTRIES[ticker])
        known = WEIGHTS.get(ticker, {})

        col_map, col_legend = st.columns([3, 1])

        with col_map:
            map_df = pd.DataFrame({"iso": countries, "status": "In fund"})
            fig = px.choropleth(
                map_df,
                locations="iso",
                locationmode="ISO-3",
                color="status",
                color_discrete_map={"In fund": color},
            )
            fig.update_geos(
                showframe=False,
                showcountries=True,
                countrycolor="#d0d0d0",
                projection_type="natural earth",
            )
            fig.update_layout(showlegend=False, margin=dict(l=0, r=0, t=10, b=0))
            st.plotly_chart(fig, use_container_width=True)

        with col_legend:
            st.markdown(f"**Countries in {choice}**")

            def swatch(hex_color):
                return (
                    f'<span style="display:inline-block;width:12px;height:12px;'
                    f'background:{hex_color};margin-right:8px;border-radius:2px;"></span>'
                )

            # Only countries with a verified weight are listed; the rest are grouped as "Other".
            # The map still colours every country in the fund.
            rows = [
                f"{swatch(color)}{NAMES.get(iso, iso)}: {w:.1f}%"
                for iso, w in sorted(known.items(), key=lambda kv: -kv[1])
            ]
            remainder = 100 - sum(known.values())
            if remainder > 0.05:
                rows.append(f"{swatch(color)}Other countries: {remainder:.1f}%")

            st.markdown("<br>".join(rows), unsafe_allow_html=True)
            st.caption(
                "Weights are a single snapshot applied to all dates. "
                "Countries without a verified weight are grouped under Other countries."
            )

st.markdown("---")
st.markdown("**Takeaway:** TODO: replace with what your charts show.")
