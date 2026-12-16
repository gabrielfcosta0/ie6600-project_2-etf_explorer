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
    "VFV": "VFV (US-S&P 500)",
    "VDU": "VDU (Developed ex-US)",
    "XEMC": "XEMC (Emerging Markets ex-China)",
    "XEC": "XEC (Emerging Markets)",
    "ZGLD": "ZGLD (Gold)",
    "XEQT": "XEQT (All-Equity Portfolio)",
    "XWD": "XWD (World Developed)",
}
TICKER_BY_LABEL = {label: ticker for ticker, label in LABELS.items()}

# Map color for each fund (the same color is used on the map and in the legend)
FUND_COLORS = {
    "VT": "#1f4e79",
    "VOO": "#2a9d8f",
    "VEA": "#e76f51",
    "VWO": "#8e44ad",
    "BSV": "#e9c46a",
    "VFV": "#c0392b",
    "VDU": "#16a085",
    "XEMC": "#d35400",
    "XEC": "#2c3e50",
    "XEQT": "#7f8c8d",
    "XWD": "#b7950b",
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
    "VFV": US,
    "VDU": DEVELOPED_EX_US | {"KOR"},
    "XEMC": EMERGING - {"CHN"},
    "XEC": EMERGING,
    "XEQT": US | DEVELOPED_EX_US | EMERGING,
    "XWD": US | DEVELOPED_EX_US,
}  # ZGLD is excluded on purpose: no map or holdings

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
    "VFV": {"USA": 100.0},
    "VDU": {"JPN": 21.5, "GBR": 11.6, "CAN": 11.2, "KOR": 7.6, "CHE": 7.4,
            "FRA": 6.9, "DEU": 6.4, "AUS": 5.7, "NLD": 3.5, "ESP": 3.0},
    "XEMC": {"TWN": 36.1, "KOR": 26.7, "IND": 13.3, "BRA": 5.1, "ZAF": 3.7},
    "XEC": {"TWN": 28.7, "KOR": 19.0, "CHN": 18.7, "IND": 12.9},
    "XEQT": {"USA": 45.0, "CAN": 25.0},
    "XWD": {"USA": 71.0, "JPN": 6.0, "GBR": 3.9},
}

# Top holdings as a percent of total net assets (Vanguard factsheets, as of Sep 30, 2026).
# VOO's factsheet shows only its top seven. BSV's factsheet lists bond categories, not holdings.
HOLDINGS = {
    "VT": [
        ("NVIDIA", 4.6), ("Apple", 4.1), ("Microsoft", 3.3), ("Alphabet", 3.1),
        ("Amazon", 2.1), ("TSMC", 1.6), ("Broadcom", 1.4), ("Meta Platforms", 1.4),
        ("Micron", 1.0), ("Tesla", 0.9),
    ],
    "VOO": [
        ("NVIDIA", 8.4), ("Apple", 7.4), ("Microsoft", 5.8), ("Alphabet", 5.5),
        ("Amazon", 3.7), ("Broadcom", 2.5), ("Meta Platforms", 2.4),
    ],
    "VEA": [
        ("Samsung Electronics", 3.2), ("SK hynix", 2.3), ("ASML", 2.2), ("HSBC", 1.1),
        ("Roche", 0.9), ("Shell", 0.9), ("Royal Bank of Canada", 0.9), ("Novartis", 0.8),
        ("Mitsubishi UFJ Financial", 0.8), ("AstraZeneca", 0.8),
    ],
    "VWO": [
        ("TSMC", 16.4), ("Tencent", 2.9), ("Alibaba", 2.2), ("MediaTek", 1.9),
        ("Delta Electronics", 1.0), ("China Construction Bank", 1.0), ("Hon Hai (Foxconn)", 0.8),
        ("ICBC", 0.7), ("HDFC Bank", 0.7), ("Reliance Industries", 0.7),
    ],
    "VFV": [
        ("Apple", 8.15), ("NVIDIA", 5.82), ("Microsoft", 5.70), ("Amazon", 4.00),
        ("Alphabet (both classes)", 4.92), ("Broadcom", 2.43), ("Meta Platforms", 2.20),
        ("Tesla", 1.84), ("Eli Lilly", 1.76),
    ],
    "VDU": [
        ("Samsung Electronics", 2.18), ("SK hynix", 1.75), ("ASML", 1.64), ("Roche", 1.10),
        ("HSBC", 0.91), ("Novartis", 0.91), ("Shell", 0.90), ("AstraZeneca", 0.88),
        ("Nestle", 0.86), ("Royal Bank of Canada", 0.85),
    ],
    "XEC": [
        ("Taiwan Semiconductor", 10.46), ("Tencent", 4.12), ("Samsung Electronics", 3.63),
        ("Alibaba", 2.70), ("SK hynix", 2.11), ("HDFC Bank", 0.99), ("Reliance Industries", 0.85),
    ],
    # XEQT holds other iShares ETFs, not stocks, so these rows are underlying funds.
    "XEQT": [
        ("iShares S&P/TSX Capped Composite", 25.82), ("iShares Core S&P Total US", 25.46),
        ("iShares MSCI EAFE IMI", 24.57), ("iShares Core S&P Total US Stock", 18.72),
        ("iShares MSCI Emerging Markets", 5.36),
    ],
    "XWD": [
        ("NVIDIA", 5.34), ("Apple", 4.80), ("Microsoft", 3.55), ("Amazon", 2.41),
        ("Alphabet", 2.13),
    ],
}

# Source note shown under each fund's legend
DEFAULT_NOTE = "Country weights and holdings from Vanguard factsheets, as of Sep 30, 2026."
NOTES = {
    "VFV": "VFV: country and holdings from Vanguard Canada, as at Nov 30, 2026. Alphabet's two share classes are combined.",
    "VDU": "VDU: country and holdings from Vanguard Canada, as at Nov 30, 2026.",
    "XEMC": "XEMC: country weights are the MSCI Emerging Markets ex China index (a proxy for the fund). No holdings percentages were found, so none are shown.",
    "XEC": "XEC: country weights are the MSCI Emerging Markets IMI index as of Oct 2026 (a proxy). Holdings are from stockanalysis, Jan 9, 2026. The iShares ETF it holds is left out.",
    "XEQT": "XEQT is a fund of funds. Its country split is approximate, from the target allocation (Canada 25%, US 45%, developed ex-US 25%, emerging 5%). Holdings are underlying iShares ETFs, from a June 2026 factsheet.",
    "XWD": "XWD: MarketScreener (Dec 2026) and stockanalysis disagree, so these figures are approximate. Only five holdings were found.",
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
DEFAULT_FUNDS = [LABELS[t] for t in ["VT", "VOO", "VEA", "VWO", "BSV", "IAU"]]
funds = st.sidebar.multiselect("Funds", list(LABELS.values()), default=DEFAULT_FUNDS)
if not funds:
    st.warning("Select at least one fund.")
    st.stop()

min_date, max_date = df.index.min().to_pydatetime(), df.index.max().to_pydatetime()
all_years = sorted(df.index.year.unique().tolist())
first_year, last_year = all_years[0], all_years[-1]


def years_to_dates(s, e):
    lo = max(min_date, pd.Timestamp(f"{s}-01-01").to_pydatetime())
    hi = min(max_date, pd.Timestamp(f"{e}-12-31").to_pydatetime())
    return lo, hi


def set_range(s, e):
    # Quick presets: update the year selectors and the slider together
    st.session_state["start_year"] = s
    st.session_state["end_year"] = e
    st.session_state["date_range"] = years_to_dates(s, e)


def on_year_change():
    s, e = st.session_state["start_year"], st.session_state["end_year"]
    if s <= e:
        st.session_state["date_range"] = years_to_dates(s, e)


def on_slider_change():
    lo, hi = st.session_state["date_range"]
    st.session_state["start_year"] = lo.year
    st.session_state["end_year"] = hi.year


def set_common_start(selected):
    # Start the range on the first week where every selected fund has a price
    common = df[list(selected)].dropna()
    if common.empty:
        return
    lo = common.index.min().to_pydatetime()
    st.session_state["date_range"] = (lo, max_date)
    st.session_state["start_year"] = lo.year
    st.session_state["end_year"] = last_year


if "date_range" not in st.session_state:
    set_range(first_year, last_year)

st.sidebar.markdown("**Quick ranges**")
q1, q2 = st.sidebar.columns(2)
q1.button("2020 to now", on_click=set_range, args=(2020, last_year))
q2.button("2022 to now", on_click=set_range, args=(2022, last_year))
q3, q4 = st.sidebar.columns(2)
q3.button("Last 5 years", on_click=set_range, args=(max(first_year, last_year - 4), last_year))
q4.button("Full history", on_click=set_range, args=(first_year, last_year))
st.sidebar.button(
    "Common start for selected funds",
    on_click=set_common_start,
    args=(tuple(funds),),
)

st.sidebar.selectbox("Start year", all_years, key="start_year", on_change=on_year_change)
st.sidebar.selectbox("End year", all_years, key="end_year", on_change=on_year_change)
date_range = st.sidebar.slider(
    "Date range", min_date, max_date, key="date_range", on_change=on_slider_change
)

start, end = date_range
if start.year > end.year:
    st.sidebar.error("Start year must be on or before end year.")
    st.stop()

# Filtered data
sub = df.loc[start:end, funds]

# Some funds start later (e.g. ZGLD in 2024). Hide funds with no prices in this range.
no_data = sub.columns[sub.isna().all()].tolist()
if no_data:
    st.warning(
        "No prices in this date range for: " + ", ".join(no_data)
        + ". They are hidden from the charts until the range includes their data."
    )
    sub = sub.drop(columns=no_data)
if sub.empty:
    st.warning("None of the selected funds have data in this date range. Widen the range.")
    st.stop()

sub_ret = sub.pct_change()

st.title("Multi-Asset ETF Explorer: Diversification Across Asset Classes")
st.markdown(
    "This app explores the weekly closing prices of a variety of ETFs, allowing for a quick and easy "
    "comparison between the different assets across different time ranges. The different visualisations "
    "provide distinct insights into the ETFs, ranging from yearly performance to their actual composition. "
    "All the values have been adjusted to be displayed in USD."
)

tab_growth, tab_risk, tab_years, tab_map = st.tabs(
    ["Growth of $10,000", "Risk vs. return", "Calendar-year returns", "World map"]
)

with tab_growth:
    # Each fund starts at $10,000 on its first available week
    growth = sub.apply(lambda c: c / c.dropna().iloc[0] * 10_000)
    fig = px.line(growth, labels={"value": "Value ($)", "date": ""})
    st.plotly_chart(fig, use_container_width=True)

with tab_risk:
    # Each fund uses only the weeks it has data for
    ann_return = sub_ret.apply(
        lambda r: (1 + r.dropna()).prod() ** (52 / r.count()) - 1
    )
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
    yearly = sub_ret.groupby(sub_ret.index.year).apply(
        lambda x: (1 + x).prod(min_count=1) - 1
    )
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
        st.info("Select a fund other than IAU, NVDA, or ZGLD in the sidebar to see its country exposure.")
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

            top = HOLDINGS.get(ticker)
            if top:
                st.markdown(f"**Top holdings in {choice}**")
                h_rows = [f"{swatch(color)}{name}: {w:.1f}%" for name, w in top]
                other_holdings = 100 - sum(w for _, w in top)
                h_rows.append(f"{swatch(color)}Other holdings: {other_holdings:.1f}%")
                st.markdown("<br>".join(h_rows), unsafe_allow_html=True)
            st.caption(NOTES.get(ticker, DEFAULT_NOTE))

st.markdown("---")
st.markdown(
    "**Takeaway:** The purpose of this app is not to direct the viewer into any specific investments. "
    "A popular saying in the finance world is that past performance is not a guarantee of future returns. "
    "This is merely an informational tool. Having said that, in the date range comprised in our database, "
    "investments in the US-S&P 500 have yielded the highest returns among the broad-market index funds shown."
)
