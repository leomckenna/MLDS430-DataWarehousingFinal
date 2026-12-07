-- Daily series (business days), joined on date.
-- Full outer join: the two series start in different years, so neither side is allowed to drop the other's dates.

select
    coalesce(t.observation_date, h.observation_date)    as observation_date,
    t.spread_10y_3m,
    h.high_yield_spread
from {{ ref('stg_t10y3m') }} as t
full outer join {{ ref('stg_bamlh0a0hym2') }} as h
    on h.observation_date = t.observation_date
