"""
Recession signals dashboard.

Run from the repo root:  streamlit run streamlit_app/app.py
Reads RECESSION_SIGNALS.ANALYTICS.FCT_RECESSION_INDICATORS_MONTHLY using the Snowflake settings in .env.
"""
import os

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import snowflake.connector
import streamlit as st
from dotenv import load_dotenv

from recession_model import fit

load_dotenv()
st.set_page_config(page_title="Recession Signals", layout="wide")

# Columns the user can plot -> display label
INDICATORS = {
    "unemployment_rate": "Unemployment rate (%)",
    "sahm_rule": "Sahm Rule (pp)",
    "spread_10y_3m_avg": "10Y-3M Treasury spread (pp, monthly avg)",
    "high_yield_spread_avg": "High-yield credit spread (pp, monthly avg)",
    "initial_claims_avg": "Initial jobless claims (thousands, weekly avg)",
}


@st.cache_data(ttl=3600)
def load_table(table: str) -> pd.DataFrame:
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
        df = pd.read_sql(f"SELECT * FROM {table} ORDER BY MONTH_START", conn)
    finally:
        conn.close()
    df.columns = [c.lower() for c in df.columns]
    df["month_start"] = pd.to_datetime(df["month_start"])
    return df


@st.cache_resource
def train_model(features: pd.DataFrame):
    return fit(features)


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


df = load_table("FCT_RECESSION_INDICATORS_MONTHLY")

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

if not chosen:
    st.info("Pick at least one indicator.")
else:
    # One panel per indicator on a shared timeline: each keeps its own units and scale.
    fig = make_subplots(rows=len(chosen), cols=1, shared_xaxes=True, vertical_spacing=0.04,
                        subplot_titles=[INDICATORS[c] for c in chosen])
    for i, col in enumerate(chosen, start=1):
        y = view[col] / 1000 if col == "initial_claims_avg" else view[col]
        fig.add_trace(go.Scatter(x=view["month_start"], y=y, mode="lines", name=INDICATORS[col],
                                 hovertemplate="%{x|%b %Y}: %{y:,.2f}<extra></extra>"), row=i, col=1)
        if col == "initial_claims_avg":
            # log scale so the 2020 COVID spike doesn't flatten every other recession
            fig.update_yaxes(type="log", row=i, col=1)
        if col in ("spread_10y_3m_avg", "sahm_rule"):
            # reference lines: below 0 = inverted yield curve; 0.5 = Sahm Rule recession trigger
            fig.add_hline(y=0 if col == "spread_10y_3m_avg" else 0.5, line_dash="dot",
                          line_color="gray", line_width=1, row=i, col=1)
    for start, end in recession_periods(view):
        fig.add_vrect(x0=start, x1=end, fillcolor="gray", opacity=0.2, line_width=0, row="all", col=1)
    fig.update_layout(height=max(320, 230 * len(chosen)), showlegend=False,
                      margin=dict(t=40, b=20), hovermode="x unified")
    st.plotly_chart(fig, width="stretch")

# ---------------------------------------------------------------- 2. Indicator importance
st.header("Which indicators line up with recessions?")

result = train_model(load_table("FCT_RECESSION_MODEL_FEATURES"))

left, right = st.columns([1, 2])
with left:
    gap = round((result.latest_probability - result.base_rate) * 100)
    st.metric(
        f"Chance a recession starts within 12 months (as of {result.latest_month:%b %Y})",
        f"{result.latest_probability:.0%}",
        delta=f"{gap:+d} pts vs. typical month" if gap != 0 else None,
        delta_color="inverse",   # above normal = red, below = green
    )
    if gap == 0:
        st.caption("About the same as a typical month.")
    st.caption(
        f"Historically, {result.base_rate:.0%} of months fell in the 12 months before a recession "
        f"({result.n_positive} of {result.n_train} months, {result.train_start:%Y}–{result.train_end:%Y})."
    )
    st.caption("Logistic regression on standardized indicators.")
    for label, first in result.dropped.items():
        since = f"only has data since {first:%Y}" if pd.notna(first) else "has no data"
        st.caption(f"{label} is left out of the model: it {since}, too short to cover past recessions.")
    if result.test_auc is not None:
        st.caption(f"Trained on pre-2015 data only, it scored an AUC of {result.test_auc:.2f} on 2015 onward.")
    st.caption("Only a handful of recessions fall in this window, so read this as which signals lined up "
               "with past recessions, not as a forecast.")

with right:
    imp = result.importance
    colors = ["#c0392b" if c > 0 else "#2e86c1" for c in imp["coefficient"]]
    bar = go.Figure(go.Bar(
        x=imp["coefficient"], y=imp["label"], orientation="h", marker_color=colors,
        hovertemplate="%{y}: %{x:.2f}<extra></extra>",
    ))
    bar.add_vline(x=0, line_color="gray", line_width=1)
    bar.update_layout(
        height=360, margin=dict(l=10, r=10, t=30, b=10),
        title="Indicator importance (standardized coefficient)",
        xaxis_title="← lowers recession risk     raises recession risk →",
    )
    st.plotly_chart(bar, width="stretch")
