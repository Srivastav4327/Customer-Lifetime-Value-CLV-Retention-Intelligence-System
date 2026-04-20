
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select churn_risk_band
from "clv_db"."main"."churn_analysis_table"
where churn_risk_band is null



  
  
      
    ) dbt_internal_test