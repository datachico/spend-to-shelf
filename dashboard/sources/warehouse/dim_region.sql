select
    region_name,
    state_count,
    array_to_string(state_codes, ', ') as states
from read_parquet('../warehouse/exports/dim_region.parquet')
order by region_name
