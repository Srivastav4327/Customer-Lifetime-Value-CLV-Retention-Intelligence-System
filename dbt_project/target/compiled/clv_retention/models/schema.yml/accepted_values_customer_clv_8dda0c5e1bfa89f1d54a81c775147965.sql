
    
    

with all_values as (

    select
        clv_segment as value_field,
        count(*) as n_records

    from "clv_db"."main"."customer_clv"
    group by clv_segment

)

select *
from all_values
where value_field not in (
    'High Value','Medium Value','Low Value','Inactive'
)


