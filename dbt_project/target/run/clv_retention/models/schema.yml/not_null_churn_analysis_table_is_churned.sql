
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select is_churned
from "clv_db"."main"."churn_analysis_table"
where is_churned is null



  
  
      
    ) dbt_internal_test