"""
Recession signals pipeline (optional extra credit): FRED -> S3 -> Snowflake -> dbt.

Setup in your Astro project (e.g. ~/airflow_test):
  1. Copy this file into dags/.
  2. Copy the repo's extract/ folder, dbt/recession_dbt/ folder and .env into include/recession_signals/.
  3. Copy rsa_key.p8 into include/ and set SNOWFLAKE_PRIVATE_KEY_PATH=/usr/local/airflow/include/rsa_key.p8 in that .env.
  4. Put a profiles.yml (from profiles.yml.example, same key path) in include/recession_signals/recession_dbt/.
  5. Add to requirements.txt: requests, boto3, snowflake-connector-python[pandas], python-dotenv, dbt-snowflake
  6. astro dev restart
"""
from datetime import datetime, timedelta

from airflow import DAG
from airflow.providers.standard.operators.bash import BashOperator

PROJECT = "${AIRFLOW_HOME}/include/recession_signals"

default_args = {
    "owner": "leo",
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    "recession_pipeline_dag",
    description="FRED API -> S3 -> Snowflake (COPY INTO) -> dbt run -> dbt test",
    schedule="@daily",            # FRED's daily series update on business days
    start_date=datetime(2026, 12, 1),
    catchup=False,
    default_args=default_args,
    tags=["recession", "fred", "dbt"],
) as dag:

    extract = BashOperator(
        task_id="extract_fred_to_s3",
        bash_command=f"cd {PROJECT} && python -m extract.fred_to_s3",
    )

    load = BashOperator(
        task_id="load_s3_to_snowflake",
        bash_command=f"cd {PROJECT} && python -m extract.load_s3_to_snowflake",
    )

    transform = BashOperator(
        task_id="dbt_run",
        bash_command=f"cd {PROJECT}/recession_dbt && dbt deps && dbt run --profiles-dir .",
    )

    test = BashOperator(
        task_id="dbt_test",
        bash_command=f"cd {PROJECT}/recession_dbt && dbt test --profiles-dir .",
    )

    extract >> load >> transform >> test
