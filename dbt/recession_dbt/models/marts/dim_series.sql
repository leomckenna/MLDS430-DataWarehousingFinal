-- One row per FRED series, for labels and units in the app.

select
    series_id,
    series_title,
    frequency,
    units,
    seasonal_adjustment,
    observation_start,
    observation_end,
    last_updated
from {{ ref('stg_series_metadata') }}
