-- One-time Snowflake setup for the recession signals project.
-- Run in a Snowflake worksheet before the first load.

CREATE DATABASE IF NOT EXISTS RECESSION_SIGNALS;
CREATE SCHEMA IF NOT EXISTS RECESSION_SIGNALS.RAW;        -- untouched data from S3
CREATE SCHEMA IF NOT EXISTS RECESSION_SIGNALS.ANALYTICS;  -- dbt builds everything here

USE SCHEMA RECESSION_SIGNALS.RAW;

-- CSVs written by extract/fred_to_s3.py (header row, quoted text)
CREATE OR REPLACE FILE FORMAT RAW.FRED_CSV
  TYPE = CSV
  SKIP_HEADER = 1
  FIELD_OPTIONALLY_ENCLOSED_BY = '"';

-- One row per series per observation date. VALUE stays text: FRED uses "." for missing values,
-- which dbt staging turns into NULL.
CREATE TABLE IF NOT EXISTS RAW.FRED_OBSERVATIONS (
    series_id  VARCHAR,
    date       DATE,
    value      VARCHAR,
    loaded_at  TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

CREATE TABLE IF NOT EXISTS RAW.FRED_SERIES_METADATA (
    id                  VARCHAR,
    title               VARCHAR,
    frequency           VARCHAR,
    units               VARCHAR,
    seasonal_adjustment VARCHAR,
    observation_start   DATE,
    observation_end     DATE,
    last_updated        VARCHAR,
    loaded_at           TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);
