{#
  Staging logic shared by every stg_<series> model: one FRED series, typed and cleaned.
  - FRED marks missing values with "."; TRY_TO_DOUBLE turns those (and anything else non-numeric) into NULL.
  - Rows with no value are dropped, so each staging model holds only real observations.
#}
{% macro stage_fred_series(series_id, value_column) %}

select
    date                                    as observation_date,
    try_to_double(nullif(value, '.'))       as {{ value_column }}
from {{ source('fred_raw', 'fred_observations') }}
where series_id = '{{ series_id }}'
  and try_to_double(nullif(value, '.')) is not null

{% endmacro %}
