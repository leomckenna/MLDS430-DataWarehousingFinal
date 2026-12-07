-- The monthly fact should have no gaps: every month_start is exactly one month after the previous one.
-- Returns the months that break the sequence; passes when empty.

select month_start, prev_month
from (
    select
        month_start,
        lag(month_start) over (order by month_start) as prev_month
    from {{ ref('fct_recession_indicators_monthly') }}
)
where prev_month is not null
  and month_start <> dateadd(month, 1, prev_month)
