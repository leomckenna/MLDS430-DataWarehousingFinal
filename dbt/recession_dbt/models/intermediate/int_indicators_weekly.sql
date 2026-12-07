-- Weekly series. Only ICSA today; add other weekly series here with a full outer join on week_ending.

select
    observation_date    as week_ending,
    initial_claims
from {{ ref('stg_icsa') }}
