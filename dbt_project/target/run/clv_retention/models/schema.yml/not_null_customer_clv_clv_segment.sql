
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select clv_segment
from "clv_db"."main"."customer_clv"
where clv_segment is null



  
  
      
    ) dbt_internal_test