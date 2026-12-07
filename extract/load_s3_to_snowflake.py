"""
LOAD: copy the S3 files into Snowflake's RAW schema with COPY INTO.

Each run is a full refresh: truncate, then COPY INTO with FORCE = TRUE (Snowflake otherwise skips
files it has already loaded, and fred_to_s3.py rewrites the same file names every run).

Run once first:  snowflake/setup.sql   (database, schemas, raw tables, file format)
Run:             python -m extract.load_s3_to_snowflake
"""
import os

import snowflake.connector
from dotenv import load_dotenv


def connect():
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        authenticator="SNOWFLAKE_JWT",
        private_key_file=os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"],
        role=os.environ.get("SNOWFLAKE_ROLE", "ACCOUNTADMIN"),
        warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH"),
        database=os.environ.get("SNOWFLAKE_DATABASE", "RECESSION_SIGNALS"),
        schema="RAW",
    )


def main():
    load_dotenv()
    bucket = os.environ["S3_BUCKET"]
    prefix = os.environ.get("S3_PREFIX", "fred").strip("/")

    conn = connect()
    cur = conn.cursor()
    try:
        # Stage pointing at the bucket. Credentials come from .env, so no keys live in SQL files.
        cur.execute(
            f"""
            CREATE OR REPLACE STAGE RAW.FRED_S3_STAGE
              URL = 's3://{bucket}/{prefix}/'
              CREDENTIALS = (AWS_KEY_ID = %s AWS_SECRET_KEY = %s)
              FILE_FORMAT = RAW.FRED_CSV
            """,
            (os.environ["AWS_ACCESS_KEY_ID"], os.environ["AWS_SECRET_ACCESS_KEY"]),
        )

        cur.execute("TRUNCATE TABLE RAW.FRED_OBSERVATIONS")
        cur.execute("""
            COPY INTO RAW.FRED_OBSERVATIONS (series_id, date, value)
            FROM @RAW.FRED_S3_STAGE/observations/
            PATTERN = '.*[.]csv'
            FORCE = TRUE
        """)
        print("observations:", cur.fetchall())

        cur.execute("TRUNCATE TABLE RAW.FRED_SERIES_METADATA")
        cur.execute("""
            COPY INTO RAW.FRED_SERIES_METADATA
              (id, title, frequency, units, seasonal_adjustment,
               observation_start, observation_end, last_updated)
            FROM @RAW.FRED_S3_STAGE/series/
            PATTERN = '.*[.]csv'
            FORCE = TRUE
        """)
        print("metadata:", cur.fetchall())

        cur.execute("SELECT series_id, COUNT(*) FROM RAW.FRED_OBSERVATIONS GROUP BY 1 ORDER BY 1")
        for series_id, n in cur.fetchall():
            print(f"  {series_id:14s} {n:>6} rows in RAW.FRED_OBSERVATIONS")
    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    main()
