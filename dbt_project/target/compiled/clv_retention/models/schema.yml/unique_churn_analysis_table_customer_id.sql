
    
    

select
    customer_id as unique_field,
    count(*) as n_records

from "clv_db"."main"."churn_analysis_table"
where customer_id is not null
group by customer_id
having count(*) > 1


