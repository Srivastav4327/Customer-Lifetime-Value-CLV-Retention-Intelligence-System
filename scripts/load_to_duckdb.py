"""
load_to_duckdb.py
Loads all raw CSVs into a DuckDB database (clv_db.duckdb).
"""

import os
import json
import duckdb
from datetime import datetime

BASE_DIR  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR   = os.path.join(BASE_DIR, "data", "raw")
DB_PATH   = os.path.join(BASE_DIR, "clv_db.duckdb")
LOG_FILE  = os.path.join(BASE_DIR, "logs", "execution_log.json")

# ── append to existing execution log ─────────────────────────────────────────
try:
    with open(LOG_FILE) as f:
        execution_log = json.load(f)
    step_counter = [execution_log[-1]["step_id"]]
except Exception:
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
    with open(LOG_FILE, "w") as f:
        json.dump(execution_log, f, indent=2)
    print(f"[Step {step_counter[0]}] {status.upper()}: {action}")


# ── connect ───────────────────────────────────────────────────────────────────
con = duckdb.connect(DB_PATH)

TABLES = [
    "products", "customers", "orders", "order_items",
    "support_tickets", "bug_reports", "website_logs",
    "ad_campaigns", "customer_acquisition", "refunds", "subscriptions"
]

for table in TABLES:
    csv_path = os.path.join(RAW_DIR, f"{table}.csv")
    try:
        con.execute(f"DROP TABLE IF EXISTS raw_{table}")
        con.execute(f"""
            CREATE TABLE raw_{table} AS
            SELECT * FROM read_csv_auto('{csv_path}', header=true)
        """)
        count = con.execute(f"SELECT COUNT(*) FROM raw_{table}").fetchone()[0]
        log_step(
            action=f"Load raw_{table} into DuckDB",
            input_desc=csv_path,
            output_desc=f"Table raw_{table} created — {count} rows",
            state={"table": f"raw_{table}", "row_count": count}
        )
    except Exception as e:
        log_step(f"Load raw_{table}", csv_path, "", status="failure", error=e)
        con.close()
        raise

# ── verify ────────────────────────────────────────────────────────────────────
tables_in_db = con.execute("SHOW TABLES").fetchall()
log_step(
    action="DuckDB load complete",
    input_desc="11 raw CSVs",
    output_desc=f"{len(tables_in_db)} tables in DB: {[t[0] for t in tables_in_db]}",
    state={"db_path": DB_PATH}
)

con.close()
print(f"\n✅ DuckDB database ready: {DB_PATH}")
