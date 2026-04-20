"""
generate_data.py
Generates realistic synthetic data for all 11 tables across 3 domains.
Output: data/raw/*.csv
"""

import os
import random
import json
import csv
from datetime import datetime, timedelta

# ── reproducibility ──────────────────────────────────────────────────────────
random.seed(42)

BASE_DIR   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR    = os.path.join(BASE_DIR, "data", "raw")
LOG_FILE   = os.path.join(BASE_DIR, "logs", "execution_log.json")

os.makedirs(RAW_DIR, exist_ok=True)
os.makedirs(os.path.join(BASE_DIR, "logs"), exist_ok=True)

# ── logging helpers ──────────────────────────────────────────────────────────
execution_log = []
step_counter  = [0]

def log_step(action, input_desc, output_desc, status="success", state=None, error=None):
    step_counter[0] += 1
    entry = {
        "step_id":        step_counter[0],
        "timestamp":      datetime.now().isoformat(),
        "action":         action,
        "input":          input_desc,
        "output":         output_desc,
        "status":         status,
        "state_snapshot": state or {},
    }
    if error:
        entry["error"] = str(error)
    execution_log.append(entry)
    # append to file immediately
    with open(LOG_FILE, "w") as f:
        json.dump(execution_log, f, indent=2)
    print(f"[Step {step_counter[0]}] {status.upper()}: {action}")


def write_csv(filename, rows, fieldnames):
    path = os.path.join(RAW_DIR, filename)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return path


# ── helpers ──────────────────────────────────────────────────────────────────
def rand_date(start_year=2021, end_year=2024):
    start = datetime(start_year, 1, 1)
    end   = datetime(end_year, 12, 31)
    delta = end - start
    return (start + timedelta(days=random.randint(0, delta.days))).date()


def rand_date_after(base_date, max_days=400):
    if isinstance(base_date, str):
        base_date = datetime.strptime(base_date, "%Y-%m-%d").date()
    offset = random.randint(1, max_days)
    return base_date + timedelta(days=offset)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 1. COMMERCE DOMAIN
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# ── products ─────────────────────────────────────────────────────────────────
CATEGORIES = ["Electronics", "Apparel", "Home & Kitchen", "Books", "Sports", "Beauty", "Toys"]
NUM_PRODUCTS = 80

products = []
for pid in range(1, NUM_PRODUCTS + 1):
    products.append({
        "product_id": f"P{pid:04d}",
        "category":   random.choice(CATEGORIES),
        "price":      round(random.uniform(5.99, 499.99), 2),
        "name":       f"Product_{pid}",
    })

try:
    path = write_csv("products.csv", products, ["product_id", "category", "price", "name"])
    log_step("Generate products table", f"{NUM_PRODUCTS} products", f"Written to {path}",
             state={"num_products": NUM_PRODUCTS})
except Exception as e:
    log_step("Generate products table", "", "", status="failure", error=e)
    raise


# ── customers ────────────────────────────────────────────────────────────────
REFERRAL_SOURCES = ["Google Ads", "Facebook", "Organic", "Referral", "Email", "TikTok", "LinkedIn"]
NUM_CUSTOMERS = 500

customers = []
# First 50 customers have no referrer (root nodes); rest may refer to earlier customers
for cid in range(1, NUM_CUSTOMERS + 1):
    signup = rand_date(2021, 2023)
    referred_by = None
    if cid > 50 and random.random() < 0.45:
        referred_by = f"C{random.randint(1, cid-1):04d}"
    customers.append({
        "customer_id":     f"C{cid:04d}",
        "signup_date":     str(signup),
        "referral_source": random.choice(REFERRAL_SOURCES),
        "referred_by":     referred_by if referred_by else "",
        "country":         random.choice(["US", "UK", "IN", "CA", "AU", "DE", "FR"]),
        "age_group":       random.choice(["18-24", "25-34", "35-44", "45-54", "55+"]),
    })

try:
    path = write_csv("customers.csv", customers, ["customer_id", "signup_date", "referral_source", "referred_by", "country", "age_group"])
    log_step("Generate customers table", f"{NUM_CUSTOMERS} customers", f"Written to {path}",
             state={"num_customers": NUM_CUSTOMERS})
except Exception as e:
    log_step("Generate customers table", "", "", status="failure", error=e)
    raise


# ── orders ───────────────────────────────────────────────────────────────────
orders        = []
order_items   = []
order_counter = 1
item_counter  = 1

product_lookup = {p["product_id"]: p for p in products}

for customer in customers:
    num_orders = random.choices([0, 1, 2, 3, 4, 5, 6, 8, 10],
                                weights=[10, 15, 20, 20, 15, 10, 5, 3, 2])[0]
    last_date = datetime.strptime(customer["signup_date"], "%Y-%m-%d").date()

    for _ in range(num_orders):
        order_date  = rand_date_after(last_date, max_days=180)
        last_date   = order_date
        order_id    = f"O{order_counter:06d}"
        order_counter += 1

        # Generate 1–5 line items
        num_items    = random.randint(1, 5)
        chosen_prods = random.choices(products, k=num_items)
        total_amount = 0.0

        for prod in chosen_prods:
            qty   = random.randint(1, 4)
            price = round(prod["price"] * random.uniform(0.85, 1.10), 2)
            total_amount += qty * price
            order_items.append({
                "item_id":    f"I{item_counter:07d}",
                "order_id":   order_id,
                "product_id": prod["product_id"],
                "quantity":   qty,
                "price":      price,
            })
            item_counter += 1

        orders.append({
            "order_id":     order_id,
            "customer_id":  customer["customer_id"],
            "order_date":   str(order_date),
            "total_amount": round(total_amount, 2),
            "status":       random.choice(["completed", "completed", "completed", "returned", "cancelled"]),
        })

try:
    path = write_csv("orders.csv", orders, ["order_id", "customer_id", "order_date", "total_amount", "status"])
    log_step("Generate orders table", f"{len(orders)} orders", f"Written to {path}",
             state={"num_orders": len(orders)})
    path = write_csv("order_items.csv", order_items, ["item_id", "order_id", "product_id", "quantity", "price"])
    log_step("Generate order_items table", f"{len(order_items)} items", f"Written to {path}",
             state={"num_items": len(order_items)})
except Exception as e:
    log_step("Generate orders/items", "", "", status="failure", error=e)
    raise


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 2. EXPERIENCE DOMAIN
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ISSUE_TYPES   = ["billing", "shipping", "product_defect", "account_access", "refund_request", "other"]
TICKET_STATUS = ["open", "in_progress", "resolved", "closed"]
SEVERITIES    = ["low", "medium", "high", "critical"]

# ── support_tickets ───────────────────────────────────────────────────────────
support_tickets = []
bug_reports     = []
ticket_counter  = 1
bug_counter     = 1

for customer in customers:
    num_tickets = random.choices([0, 1, 2, 3, 4], weights=[40, 30, 15, 10, 5])[0]
    for _ in range(num_tickets):
        ticket_id  = f"T{ticket_counter:05d}"
        created_at = rand_date(2021, 2024)
        status     = random.choice(TICKET_STATUS)
        support_tickets.append({
            "ticket_id":   ticket_id,
            "customer_id": customer["customer_id"],
            "issue_type":  random.choice(ISSUE_TYPES),
            "created_at":  str(created_at),
            "status":      status,
            "resolved_at": str(rand_date_after(created_at, 30)) if status in ["resolved", "closed"] else "",
        })
        # 20% chance a ticket has an associated bug report
        if random.random() < 0.20:
            bug_reports.append({
                "bug_id":          f"B{bug_counter:05d}",
                "linked_ticket_id": ticket_id,
                "severity":        random.choice(SEVERITIES),
                "reported_at":     str(created_at),
                "description":     f"Bug linked to ticket {ticket_id}",
            })
            bug_counter += 1
        ticket_counter += 1

try:
    path = write_csv("support_tickets.csv", support_tickets,
                     ["ticket_id", "customer_id", "issue_type", "created_at", "status", "resolved_at"])
    log_step("Generate support_tickets table", f"{len(support_tickets)} tickets", f"Written to {path}",
             state={"num_tickets": len(support_tickets)})
    path = write_csv("bug_reports.csv", bug_reports,
                     ["bug_id", "linked_ticket_id", "severity", "reported_at", "description"])
    log_step("Generate bug_reports table", f"{len(bug_reports)} bugs", f"Written to {path}",
             state={"num_bugs": len(bug_reports)})
except Exception as e:
    log_step("Generate support/bugs", "", "", status="failure", error=e)
    raise


# ── website_logs ──────────────────────────────────────────────────────────────
EVENT_TYPES = ["page_view", "add_to_cart", "checkout", "login", "login_error",
               "search", "product_view", "logout", "password_reset"]

website_logs  = []
event_counter = 1

for customer in customers:
    num_events = random.randint(3, 60)
    base_ts    = datetime.strptime(customer["signup_date"], "%Y-%m-%d")
    for _ in range(num_events):
        base_ts += timedelta(hours=random.randint(1, 720))
        website_logs.append({
            "event_id":    f"E{event_counter:07d}",
            "customer_id": customer["customer_id"],
            "event_type":  random.choice(EVENT_TYPES),
            "timestamp":   base_ts.strftime("%Y-%m-%d %H:%M:%S"),
            "page":        random.choice(["/home", "/products", "/cart", "/checkout", "/account", "/search"]),
            "session_id":  f"S{random.randint(100000, 999999)}",
        })
        event_counter += 1

try:
    path = write_csv("website_logs.csv", website_logs,
                     ["event_id", "customer_id", "event_type", "timestamp", "page", "session_id"])
    log_step("Generate website_logs table", f"{len(website_logs)} events", f"Written to {path}",
             state={"num_events": len(website_logs)})
except Exception as e:
    log_step("Generate website_logs", "", "", status="failure", error=e)
    raise


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 3. MARKETING & FINANCE DOMAIN
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

CHANNELS = ["Google Ads", "Facebook", "Instagram", "LinkedIn", "Email", "TikTok", "Organic SEO", "Affiliate"]

# ── ad_campaigns ─────────────────────────────────────────────────────────────
ad_campaigns = []
for cmp in range(1, 41):
    ad_campaigns.append({
        "campaign_id":   f"CMP{cmp:03d}",
        "channel":       random.choice(CHANNELS),
        "spend":         round(random.uniform(500, 25000), 2),
        "start_date":    str(rand_date(2021, 2023)),
        "impressions":   random.randint(10000, 500000),
        "clicks":        random.randint(500, 20000),
    })

try:
    path = write_csv("ad_campaigns.csv", ad_campaigns,
                     ["campaign_id", "channel", "spend", "start_date", "impressions", "clicks"])
    log_step("Generate ad_campaigns table", "40 campaigns", f"Written to {path}")
except Exception as e:
    log_step("Generate ad_campaigns", "", "", status="failure", error=e)
    raise


# ── customer_acquisition ─────────────────────────────────────────────────────
acquisition = []
for customer in customers:
    campaign = random.choice(ad_campaigns)
    acquisition.append({
        "customer_id":      customer["customer_id"],
        "campaign_id":      campaign["campaign_id"],
        "acquisition_cost": round(random.uniform(2.50, 120.00), 2),
        "acquired_at":      customer["signup_date"],
    })

try:
    path = write_csv("customer_acquisition.csv", acquisition,
                     ["customer_id", "campaign_id", "acquisition_cost", "acquired_at"])
    log_step("Generate customer_acquisition table", f"{len(acquisition)} records", f"Written to {path}")
except Exception as e:
    log_step("Generate customer_acquisition", "", "", status="failure", error=e)
    raise


# ── refunds ───────────────────────────────────────────────────────────────────
refunds        = []
refund_counter = 1

returned_orders = [o for o in orders if o["status"] == "returned"]
for order in returned_orders:
    if random.random() < 0.80:   # 80% of returned orders get a refund
        refunds.append({
            "refund_id":     f"R{refund_counter:05d}",
            "order_id":      order["order_id"],
            "refund_amount": round(order["total_amount"] * random.uniform(0.5, 1.0), 2),
            "refund_date":   str(rand_date_after(order["order_date"], 15)),
            "reason":        random.choice(["wrong_item", "damaged", "not_as_described", "changed_mind"]),
        })
        refund_counter += 1

try:
    path = write_csv("refunds.csv", refunds,
                     ["refund_id", "order_id", "refund_amount", "refund_date", "reason"])
    log_step("Generate refunds table", f"{len(refunds)} refunds", f"Written to {path}")
except Exception as e:
    log_step("Generate refunds", "", "", status="failure", error=e)
    raise


# ── subscriptions ─────────────────────────────────────────────────────────────
PLAN_TYPES = ["free", "basic", "pro", "enterprise"]
subscriptions = []

for customer in customers:
    if random.random() < 0.65:    # 65% of customers have a subscription
        plan   = random.choice(PLAN_TYPES)
        start  = rand_date(2021, 2023)
        active = random.random() < 0.55   # 55% still active
        end    = "" if active else str(rand_date_after(start, 365))
        subscriptions.append({
            "subscription_id": f"SUB{len(subscriptions)+1:05d}",
            "customer_id":     customer["customer_id"],
            "plan_type":       plan,
            "start_date":      str(start),
            "end_date":        end,
            "monthly_fee":     {"free": 0, "basic": 9.99, "pro": 29.99, "enterprise": 99.99}[plan],
            "is_active":       active,
        })

try:
    path = write_csv("subscriptions.csv", subscriptions,
                     ["subscription_id", "customer_id", "plan_type", "start_date", "end_date", "monthly_fee", "is_active"])
    log_step("Generate subscriptions table", f"{len(subscriptions)} subscriptions", f"Written to {path}")
except Exception as e:
    log_step("Generate subscriptions", "", "", status="failure", error=e)
    raise


# ── Summary ───────────────────────────────────────────────────────────────────
log_step(
    action="Data Generation Complete",
    input_desc="All 11 domain tables",
    output_desc=f"CSVs written to {RAW_DIR}",
    status="success",
    state={"tables": ["products","customers","orders","order_items",
                       "support_tickets","bug_reports","website_logs",
                       "ad_campaigns","customer_acquisition","refunds","subscriptions"]}
)

print(f"\n✅ All raw CSVs generated in: {RAW_DIR}")
print(f"📋 Execution log saved to:   {LOG_FILE}")
