# Recession Signals

**Is another recession coming?** This project tracks the classic recession warning signs from FRED (Federal Reserve Economic Data) and compares how they look today with how they looked before past recessions.

MLDS 430 Data Warehousing final project · Leo McKenna

## Pipeline

```
FRED API ──► Python ──► S3 (raw CSV) ──► Snowflake RAW (COPY INTO) ──► dbt ──► Snowflake ANALYTICS ──► Streamlit
                                                   orchestrated daily by Airflow (optional)
```

| Step | Tool | Code |
|---|---|---|
| Extract | Python + FRED API | `extract/fred_to_s3.py` |
| Land | Amazon S3 | `s3://<bucket>/fred/observations/*.csv`, `fred/series/series_metadata.csv` |
| Load | Snowflake `COPY INTO` | `extract/load_s3_to_snowflake.py`, `snowflake/setup.sql` |
| Transform | dbt | `dbt/recession_dbt/` |
| Visualize | Streamlit | `streamlit_app/app.py` |
| Orchestrate | Airflow (Astro) | `airflow/dags/recession_pipeline_dag.py` |

## Data

| Series | What it is | Frequency |
|---|---|---|
| UNRATE | Unemployment rate | Monthly |
| SAHMREALTIME | Sahm Rule recession indicator | Monthly |
| USREC | NBER recession flag (1 = recession) | Monthly |
| ICSA | Initial jobless claims | Weekly (weeks end Saturday) |
| T10Y3M | 10-year minus 3-month Treasury spread | Daily (business days) |
| BAMLH0A0HYM2 | High-yield credit spread | Daily (business days) |

The list lives in `extract/series.py`.

## dbt models

```
sources (RAW)                staging (views)          intermediate (views)       marts (tables)
fred_observations ──────────► stg_unrate        ┐
                              stg_sahmrealtime  ├────► int_indicators_monthly ┐
                              stg_usrec         ┘                             │
                              stg_icsa ──────────────► int_indicators_weekly  ├──► fct_recession_indicators_monthly
                              stg_t10y3m        ┐                             │                  │
                              stg_bamlh0a0hym2  ┴────► int_indicators_daily   ┘                  ▼
                                                                              fct_recession_model_features
fred_series_metadata ───────► stg_series_metadata ───────────────────────────────► dim_series
```

- **Staging:** one model per series, built from the `stage_fred_series` macro. It turns FRED's `"."` (missing) into NULL, casts values to numbers, and drops empty rows.
- **Intermediate:** joins the series that share a grain (daily, weekly, monthly).
- **Marts:** `fct_recession_indicators_monthly` puts everything on a monthly grain. Daily and weekly series are rolled up as both a monthly average and a month-end value. `dim_series` holds each series' title and units. `fct_recession_model_features` adds the model target (below).
- **Tests:** unique/not-null keys on every model, accepted values on the recession flag, and a custom test that the monthly fact has no missing months.

## Recession model

The dashboard's second section asks which indicators have moved ahead of past recessions.

- **Target:** `recession_next_12m` = 1 if a recession starts within the next 12 months (built in dbt from `USREC`). Months already in a recession are left out, and the latest 12 months are what the model scores today.
- **Model:** logistic regression on standardized indicators (`streamlit_app/recession_model.py`), with no class reweighting so its probability stays calibrated. The app shows that probability next to the historical base rate (the share of months that fell within 12 months before a recession). The coefficients are the importance chart: positive raises recession risk, negative lowers it.
- **Check:** trained on pre-2015 data and scored on 2015 onward (a time split, no shuffling).
- **Caveat:** only a few recessions fall in the window where every indicator exists, so this shows which signals lined up with past recessions. It is not a forecast.

## Setup

1. **Keys:** copy `.env.example` to `.env` and fill it in. You'll need a FRED API key (free) and AWS keys with access to the bucket.
2. **Python:**
   ```bash
   python3 -m venv venv && source venv/bin/activate
   pip install -r requirements.txt
   ```
3. **Snowflake:** run `snowflake/setup.sql` once in a worksheet.
4. **dbt profile:** copy `dbt/recession_dbt/profiles.yml.example` into `~/.dbt/profiles.yml`.

## Run

```bash
python -m extract.fred_to_s3              # FRED -> S3
python -m extract.load_s3_to_snowflake    # S3 -> Snowflake RAW
cd dbt/recession_dbt && dbt deps && dbt build && cd ../..   # models + tests
streamlit run streamlit_app/app.py        # dashboard
```

To run it on a schedule instead, follow the setup notes at the top of `airflow/dags/recession_pipeline_dag.py`.

## Repo layout

```
recession_signals/
├── extract/              FRED -> S3 -> Snowflake scripts
├── snowflake/            one-time database setup
├── dbt/recession_dbt/    dbt project (staging, intermediate, marts, tests)
├── streamlit_app/        dashboard
├── airflow/dags/         orchestration DAG
├── requirements.txt
└── .env.example
```
