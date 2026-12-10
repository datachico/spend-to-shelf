-- One row per Brightline sales region.
with states as (
    select * from {{ ref('state_regions') }}
)

select
    region as region_name,
    count(*) as state_count,
    list(state_code order by state_code) as state_codes
from states
group by region
