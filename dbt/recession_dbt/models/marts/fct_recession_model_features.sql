-- One row per month, shaped for the recession model in streamlit_app/.
--
-- Target: does a recession START in the next 12 months?
--   recession_next_12m = 1 if any of the following 12 months is an NBER recession month, else 0.
--   Months already in a recession get NULL: the question is "is one coming?", not "are we in one?".
--   The latest 12 months also get NULL, because their future isn't known yet. These are the months
--   the model scores to answer "is another recession coming?".
--
-- Features: the monthly-average version of each indicator (one per series, to keep the model simple).

with monthly as (

    select * from {{ ref('fct_recession_indicators_monthly') }}

),

with_target as (

    select
        month_start,
        recession_flag,
        unemployment_rate,
        sahm_rule,
        spread_10y_3m_avg       as spread_10y_3m,
        high_yield_spread_avg   as high_yield_spread,
        initial_claims_avg      as initial_claims,
        max(recession_flag) over (
            order by month_start rows between 1 following and 12 following)    as recession_in_next_12m,
        count(recession_flag) over (
            order by month_start rows between 1 following and 12 following)    as future_months_known
    from monthly

)

select
    month_start,
    unemployment_rate,
    sahm_rule,
    spread_10y_3m,
    high_yield_spread,
    initial_claims,
    case
        when recession_flag = 1          then null   -- already in a recession
        when future_months_known < 12    then null   -- future not known yet
        else recession_in_next_12m
    end                                                 as recession_next_12m,
    (recession_flag = 0 and future_months_known < 12)   as is_scoring_month
from with_target
order by month_start
