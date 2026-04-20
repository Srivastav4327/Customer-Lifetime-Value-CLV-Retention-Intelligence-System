
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select customer_id
from "clv_db"."main"."churn_analysis_table"
where customer_id is null



  
  
      
    ) dbt_internal_test