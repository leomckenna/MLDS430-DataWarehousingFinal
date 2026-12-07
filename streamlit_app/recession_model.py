"""
Simple recession model: which indicators have moved ahead of past recessions?

- Data: ANALYTICS.FCT_RECESSION_MODEL_FEATURES (built by dbt), one row per month.
- Target: recession_next_12m (does a recession start in the next 12 months).
- Model: logistic regression on standardized features. Standardizing puts every indicator on the same
  scale, so the size of each coefficient shows how strongly it moves the predicted risk.
- No class reweighting, so the predicted probability stays calibrated to how often recession-ahead
  months actually happen (the base rate), and can be compared directly against it.

With only a handful of recessions in the data, treat this as "which signals lined up with past
recessions", not as a forecast you'd trade on.
"""
from dataclasses import dataclass

import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

FEATURES = {
    "unemployment_rate": "Unemployment rate",
    "sahm_rule": "Sahm Rule",
    "spread_10y_3m": "10Y-3M Treasury spread",
    "high_yield_spread": "High-yield credit spread",
    "initial_claims": "Initial jobless claims",
}
TARGET = "recession_next_12m"
TEST_START = "2015-01-01"   # train on earlier months, test on later ones (time split, no shuffling)
MIN_POSITIVE_MONTHS = 24    # an indicator needs history covering at least ~2 pre-recession windows to be used


@dataclass
class ModelResult:
    importance: pd.DataFrame        # feature, label, coefficient
    latest_month: pd.Timestamp      # most recent month with every indicator
    latest_probability: float       # model's probability of a recession starting within 12 months
    train_start: pd.Timestamp
    train_end: pd.Timestamp
    n_train: int
    n_positive: int
    base_rate: float                # share of training months that came within 12 months before a recession
    test_auc: float | None          # None if the test period has only one class
    dropped: dict                   # indicator label -> first month it has data, for indicators left out


def build_model():
    return make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=1000),
    )


def usable_features(df: pd.DataFrame) -> tuple[list[str], dict]:
    """Keep indicators whose history overlaps enough pre-recession months to learn from.
    Some FRED series (e.g. the ICE BofA high-yield spread) only publish a few recent years."""
    labeled = df.dropna(subset=[TARGET])
    keep, dropped = [], {}
    for col, label in FEATURES.items():
        positives = labeled.loc[labeled[col].notna(), TARGET].sum()
        if positives >= MIN_POSITIVE_MONTHS:
            keep.append(col)
        else:
            first = df.loc[df[col].notna(), "month_start"].min()
            dropped[label] = first
    return keep, dropped


def fit(df: pd.DataFrame) -> ModelResult:
    cols, dropped = usable_features(df)
    if not cols:
        raise ValueError("No indicator has enough history before past recessions to train on.")
    complete = df.dropna(subset=cols)
    labeled = complete.dropna(subset=[TARGET])
    X, y = labeled[cols], labeled[TARGET].astype(int)

    # 1. Honest check: fit on the past, score the later period it never saw
    cutoff = pd.Timestamp(TEST_START)
    train, test = labeled[labeled["month_start"] < cutoff], labeled[labeled["month_start"] >= cutoff]
    test_auc = None
    if train[TARGET].nunique() == 2 and test[TARGET].nunique() == 2:
        check = build_model().fit(train[cols], train[TARGET].astype(int))
        test_auc = roc_auc_score(test[TARGET].astype(int), check.predict_proba(test[cols])[:, 1])

    # 2. Final model on all labeled months, for the importance chart and today's reading
    model = build_model().fit(X, y)
    coefs = model.named_steps["logisticregression"].coef_[0]
    importance = (
        pd.DataFrame({"feature": cols, "label": [FEATURES[c] for c in cols], "coefficient": coefs})
        .assign(strength=lambda d: d["coefficient"].abs())
        .sort_values("strength")
    )

    latest = complete.sort_values("month_start").iloc[-1]
    latest_probability = float(model.predict_proba(latest[cols].to_frame().T.astype(float))[:, 1][0])

    return ModelResult(
        importance=importance,
        latest_month=latest["month_start"],
        latest_probability=latest_probability,
        train_start=labeled["month_start"].min(),
        train_end=labeled["month_start"].max(),
        n_train=len(labeled),
        n_positive=int(y.sum()),
        base_rate=float(y.mean()),
        test_auc=test_auc,
        dropped=dropped,
    )
