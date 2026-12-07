select
    id                                  as series_id,
    title                               as series_title,
    frequency,
    units,
    seasonal_adjustment,
    observation_start,
    observation_end,
    last_updated
from {{ source('fred_raw', 'fred_series_metadata') }}
