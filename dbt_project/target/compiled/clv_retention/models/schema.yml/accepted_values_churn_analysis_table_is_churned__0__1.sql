
    
    

with all_values as (

    select
        is_churned as value_field,
        count(*) as n_records

    from "clv_db"."main"."churn_analysis_table"
    group by is_churned

)

select *
from all_values
where value_field not in (
    '0','1'
)


