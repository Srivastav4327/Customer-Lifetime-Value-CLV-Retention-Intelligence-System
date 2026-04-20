
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

with all_values as (

    select
        churn_risk_band as value_field,
        count(*) as n_records

    from "clv_db"."main"."churn_analysis_table"
    group by churn_risk_band

)

select *
from all_values
where value_field not in (
    'Very High Risk','High Risk','Medium Risk','Low Risk'
)



  
  
      
    ) dbt_internal_test