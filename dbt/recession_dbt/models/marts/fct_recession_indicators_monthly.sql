-- One row per month: every indicator on a common monthly grain, plus the recession flag.
--
-- Daily and weekly series are rolled up two ways so the choice can be made after exploring the data:
--   *_avg       = mean of the month's observations
--   *_month_end = the last observation in the month
-- TODO: once you've picked one per series, drop the other column.

with daily as (

    select
        date_trunc('month', observation_date)                        as month_start,
        avg(spread_10y_3m)                                           as spread_10y_3m_avg,
        max_by(spread_10y_3m, observation_date)                      as spread_10y_3m_month_end,
        avg(high_yield_spread)                                       as high_yield_spread_avg,
        max_by(high_yield_spread, observation_date)                  as high_yield_spread_month_end
    from {{ ref('int_indicators_daily') }}
    group by 1

),

weekly as (

    -- a week is assigned to the month its week-ending Saturday falls in
    select
        date_trunc('month', week_ending)                             as month_start,
        avg(initial_claims)                                          as initial_claims_avg,
        max_by(initial_claims, week_ending)                          as initial_claims_month_end
    from {{ ref('int_indicators_weekly') }}
    group by 1

)

select
    m.month_start,
    m.recession_flag,
    m.unemployment_rate,
    m.sahm_rule,
    d.spread_10y_3m_avg,
    d.spread_10y_3m_month_end,
    d.high_yield_spread_avg,
    d.high_yield_spread_month_end,
    w.initial_claims_avg,
    w.initial_claims_month_end

from {{ ref('int_indicators_monthly') }} as m
left join daily  as d on d.month_start = m.month_start
left join weekly as w on w.month_start = m.month_start
order by m.month_start
