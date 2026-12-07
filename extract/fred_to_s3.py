"""
EXTRACT: pull every series in series.py from the FRED API and land it in S3 as CSV, unchanged.

    s3://<bucket>/<prefix>/observations/<SERIES_ID>.csv   series_id, date, value   (full history)
    s3://<bucket>/<prefix>/series/series_metadata.csv      one row per series

Each run overwrites the files with a fresh full-history snapshot, so reruns never duplicate data.
FRED marks missing values with "." - that is left as-is here and cleaned in dbt staging.

Run:  python -m extract.fred_to_s3
"""
import csv
import io
import os
import time

import boto3
import requests
from dotenv import load_dotenv

from extract.series import SERIES

FRED_BASE = "https://api.stlouisfed.org/fred"
METADATA_FIELDS = ["id", "title", "frequency", "units", "seasonal_adjustment",
                   "observation_start", "observation_end", "last_updated"]


def fred_get(endpoint: str, api_key: str, **params) -> dict:
    """GET a FRED endpoint, retrying on rate limits / server errors."""
    params.update(api_key=api_key, file_type="json")
    for attempt in range(1, 4):
        resp = requests.get(f"{FRED_BASE}/{endpoint}", params=params, timeout=30)
        if resp.status_code == 429 or resp.status_code >= 500:
            wait = 2 ** attempt
            print(f"  FRED returned {resp.status_code}; retrying in {wait}s")
            time.sleep(wait)
            continue
        resp.raise_for_status()
        return resp.json()
    resp.raise_for_status()


def to_csv(rows: list[dict], fields: list[str]) -> bytes:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def main():
    load_dotenv()
    api_key = os.environ["FRED_API_KEY"]
    bucket = os.environ["S3_BUCKET"]
    prefix = os.environ.get("S3_PREFIX", "fred").strip("/")
    s3 = boto3.client("s3", region_name=os.environ.get("AWS_REGION"))

    metadata = []
    for series_id in SERIES:
        info = fred_get("series", api_key, series_id=series_id)["seriess"][0]
        metadata.append(info)

        observations = fred_get("series/observations", api_key, series_id=series_id)["observations"]
        rows = [{"series_id": series_id, "date": o["date"], "value": o["value"]} for o in observations]
        key = f"{prefix}/observations/{series_id}.csv"
        s3.put_object(Bucket=bucket, Key=key, Body=to_csv(rows, ["series_id", "date", "value"]))
        print(f"{series_id:14s} {len(rows):>6} rows  "
              f"{rows[0]['date']} to {rows[-1]['date']}  -> s3://{bucket}/{key}")
        time.sleep(0.5)  # FRED allows ~120 requests/minute

    key = f"{prefix}/series/series_metadata.csv"
    s3.put_object(Bucket=bucket, Key=key, Body=to_csv(metadata, METADATA_FIELDS))
    print(f"metadata       {len(metadata):>6} rows  -> s3://{bucket}/{key}")


if __name__ == "__main__":
    main()
