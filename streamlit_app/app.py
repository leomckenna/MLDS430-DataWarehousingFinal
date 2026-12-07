"""
Recession signals dashboard.

Run from the repo root:  streamlit run streamlit_app/app.py
Reads RECESSION_SIGNALS.ANALYTICS.FCT_RECESSION_INDICATORS_MONTHLY using the Snowflake settings in .env.
"""
import os

import pandas as pd
import plotly.graph_objects as go
import snowflake.connector
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
st.set_page_config(page_title="Recession Signals", layout="wide")

# Columns the user can plot -> display label
INDICATORS = {
    "unemployment_rate": "Unemployment rate (%)",
    "sahm_rule": "Sahm Rule (pp)",
    "spread_10y_3m_avg": "10Y-3M Treasury spread (pp, monthly avg)",
    "high_yield_spread_avg": "High-yield credit spread (pp, monthly avg)",
    "initial_claims_avg": "Initial jobless claims (weekly avg)",
}


@st.cache_data(ttl=3600)
def load_data() -> pd.DataFrame:
    conn = snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        authenticator="SNOWFLAKE_JWT",
        private_key_file=os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"],
        role=os.environ.get("SNOWFLAKE_ROLE", "ACCOUNTADMIN"),
        warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH"),
        database=os.environ.get("SNOWFLAKE_DATABASE", "RECESSION_SIGNALS"),
        schema="ANALYTICS",
    )
    try:
        df = pd.read_sql("SELECT * FROM FCT_RECESSION_INDICATORS_MONTHLY ORDER BY MONTH_START", conn)
    finally:
        conn.close()
    df.columns = [c.lower() for c in df.columns]
    df["month_start"] = pd.to_datetime(df["month_start"])
    return df


def recession_periods(df: pd.DataFrame) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Start/end months of each run of recession_flag == 1, for shading."""
    periods, start = [], None
    for month, flag in zip(df["month_start"], df["recession_flag"].fillna(0)):
        if flag == 1 and start is None:
            start = month
        elif flag != 1 and start is not None:
            periods.append((start, month))
            start = None
    if start is not None:
        periods.append((start, df["month_start"].max()))
    return periods


df = load_data()

st.title("Is another recession coming?")
st.caption("Classic recession warning signals from FRED. Shaded bands are NBER-dated recessions.")

# ---------------------------------------------------------------- 1. Indicator trends
st.header("Indicator trends")

col1, col2 = st.columns([2, 3])
with col1:
    chosen = st.multiselect(
        "Indicators", list(INDICATORS), default=["unemployment_rate"], format_func=INDICATORS.get
    )
with col2:
    first, last = df["month_start"].min().year, df["month_start"].max().year
    years = st.slider("Years", first, last, (max(first, 1980), last))

view = df[df["month_start"].dt.year.between(*years)]

fig = go.Figure()
for start, end in recession_periods(view):
    fig.add_vrect(x0=start, x1=end, fillcolor="gray", opacity=0.2, line_width=0)
for col in chosen:
    fig.add_trace(go.Scatter(x=view["month_start"], y=view[col], mode="lines", name=INDICATORS[col]))
fig.update_layout(height=450, hovermode="x unified", legend=dict(orientation="h", y=-0.15))
st.plotly_chart(fig, use_container_width=True)

if len(chosen) > 1:
    st.info("These indicators have different units. Compare one or two at a time, or standardize them first.")

# ---------------------------------------------------------------- 2. Indicator importance
st.header("Which indicators line up with recessions?")

# TODO: build the ML pipeline: features = the indicator columns, target = recession_flag
# (consider a lead, e.g. "recession within the next 12 months", so the model predicts rather than describes),
# fit a model, and plot its feature importances here with a horizontal bar chart.
st.write("Coming soon: variable importance from the recession model.")
