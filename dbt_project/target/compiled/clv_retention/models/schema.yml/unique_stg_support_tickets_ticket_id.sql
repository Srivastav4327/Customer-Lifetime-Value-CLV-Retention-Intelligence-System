
    
    

select
    ticket_id as unique_field,
    count(*) as n_records

from "clv_db"."main"."stg_support_tickets"
where ticket_id is not null
group by ticket_id
having count(*) > 1


