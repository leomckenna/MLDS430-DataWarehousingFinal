-- Monthly series (FRED dates them on the 1st of the month), joined on month.

select
    coalesce(u.observation_date, s.observation_date, r.observation_date)  as month_start,
    u.unemployment_rate,
    s.sahm_rule,
    r.recession_flag
from {{ ref('stg_usrec') }} as r
full outer join {{ ref('stg_unrate') }} as u
    on u.observation_date = r.observation_date
full outer join {{ ref('stg_sahmrealtime') }} as s
    on s.observation_date = coalesce(r.observation_date, u.observation_date)
