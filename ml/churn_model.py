"""
churn_model.py
XGBoost churn prediction pipeline.
Reads churn_analysis_table from DuckDB, engineers features,
trains model, outputs churn_probability_score to Gold layer.
"""

import os
import json
import duckdb
import pandas as pd
import numpy as np
from datetime import datetime
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.metrics import (roc_auc_score, classification_report,
                             confusion_matrix, roc_curve)
try:
    from xgboost import XGBClassifier
    MODEL_TYPE = "XGBoost"
except ImportError:
    from sklearn.linear_model import LogisticRegression
    MODEL_TYPE = "LogisticRegression"

BASE_DIR  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH   = os.path.join(BASE_DIR, "clv_db.duckdb")
GOLD_DIR  = os.path.join(BASE_DIR, "data", "gold")
LOG_FILE  = os.path.join(BASE_DIR, "logs", "execution_log.json")

os.makedirs(GOLD_DIR, exist_ok=True)

# ── logging ───────────────────────────────────────────────────────────────────
with open(LOG_FILE) as f:
    execution_log = json.load(f)
step_counter = [execution_log[-1]["step_id"]]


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


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 1. LOAD DATA FROM DUCKDB MART
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
try:
    con = duckdb.connect(DB_PATH)
    df = con.execute("SELECT * FROM churn_analysis_table").df()
    clv_df = con.execute("SELECT * FROM customer_clv").df()
    con.close()
    log_step("Load churn_analysis_table", f"DuckDB: {DB_PATH}",
             f"{len(df)} rows, {len(df.columns)} columns",
             state={"shape": list(df.shape)})
except Exception as e:
    log_step("Load data", "", "", status="failure", error=e)
    raise

print(f"\nDataset shape: {df.shape}")
print(f"Churn rate   : {df['is_churned'].mean():.2%}")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 2. FEATURE ENGINEERING
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
try:
    # Encode categorical columns
    cat_cols = ["country", "age_group", "plan_type", "churn_risk_band"]
    le = LabelEncoder()
    for col in cat_cols:
        if col in df.columns:
            df[col + "_enc"] = le.fit_transform(df[col].fillna("Unknown").astype(str))

    # Derived features
    df["revenue_per_session"] = np.where(df["total_sessions"] > 0,
                                          df["total_spent"] / df["total_sessions"], 0)
    df["ticket_per_order"]    = np.where(df["order_count"] > 0,
                                          df["ticket_count"] / df["order_count"], 0)
    df["login_error_rate"]    = np.where(df["total_sessions"] > 0,
                                          df["login_errors"] / df["total_sessions"], 0)
    df["days_per_order"]      = np.where(df["order_count"] > 0,
                                          df["lifespan_days"] / df["order_count"], 999)

    FEATURE_COLS = [
        "order_count", "total_spent", "avg_order_value", "lifespan_days",
        "days_since_last_order", "refund_ratio", "ticket_count", "login_errors",
        "cart_adds", "total_sessions", "checkout_rate", "monthly_fee",
        "revenue_per_session", "ticket_per_order", "login_error_rate", "days_per_order",
        "country_enc", "age_group_enc", "plan_type_enc",
    ]
    # keep only existing
    FEATURE_COLS = [c for c in FEATURE_COLS if c in df.columns]

    X = df[FEATURE_COLS].fillna(0)
    y = df["is_churned"]

    log_step("Feature engineering", f"{len(FEATURE_COLS)} features",
             f"X shape: {X.shape}", state={"features": FEATURE_COLS})
except Exception as e:
    log_step("Feature engineering", "", "", status="failure", error=e)
    raise


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 3. TRAIN / TEST SPLIT
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)
log_step("Train/test split", "80/20 stratified", f"Train={len(X_train)}, Test={len(X_test)}")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 4. MODEL TRAINING
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
try:
    if MODEL_TYPE == "XGBoost":
        model = XGBClassifier(
            n_estimators=200,
            max_depth=5,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            use_label_encoder=False,
            eval_metric="logloss",
            random_state=42,
            n_jobs=-1,
        )
        model.fit(X_train, y_train,
                  eval_set=[(X_test, y_test)],
                  verbose=False)
    else:
        scaler = StandardScaler()
        X_train = scaler.fit_transform(X_train)
        X_test  = scaler.transform(X_test)
        model   = LogisticRegression(max_iter=1000, random_state=42)
        model.fit(X_train, y_train)

    y_pred_proba = model.predict_proba(X_test)[:, 1]
    y_pred       = (y_pred_proba >= 0.5).astype(int)

    auc  = roc_auc_score(y_test, y_pred_proba)
    report = classification_report(y_test, y_pred, output_dict=True)

    print(f"\n{'='*50}")
    print(f"  Model: {MODEL_TYPE}")
    print(f"  ROC-AUC : {auc:.4f}")
    print(f"  Accuracy: {report['accuracy']:.4f}")
    print(classification_report(y_test, y_pred))
    print(f"{'='*50}\n")

    log_step(f"Train {MODEL_TYPE} model", f"Features: {len(FEATURE_COLS)}",
             f"ROC-AUC={auc:.4f}, Accuracy={report['accuracy']:.4f}",
             state={"auc": auc, "model": MODEL_TYPE})
except Exception as e:
    log_step("Model training", "", "", status="failure", error=e)
    raise


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 5. SCORE ALL CUSTOMERS → GOLD LAYER
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
try:
    X_all   = df[FEATURE_COLS].fillna(0)
    if MODEL_TYPE == "LogisticRegression":
        X_all = scaler.transform(X_all)
    all_proba = model.predict_proba(X_all)[:, 1]

    output_df = df[["customer_id", "is_churned", "churn_risk_band"]].copy()
    output_df["churn_probability_score"] = np.round(all_proba, 4)
    output_df["churn_tier"] = pd.cut(
        output_df["churn_probability_score"],
        bins=[0, 0.25, 0.50, 0.75, 1.0],
        labels=["Low Risk", "Moderate Risk", "High Risk", "Critical Risk"],
    )
    output_df["model_version"] = MODEL_TYPE
    output_df["scored_at"]     = datetime.now().isoformat()

    # Merge with CLV data
    gold_df = output_df.merge(
        clv_df[["customer_id", "net_revenue", "clv_segment",
                "order_count", "avg_order_value", "recency_score",
                "frequency_score", "monetary_score"]],
        on="customer_id", how="left"
    )

    gold_path = os.path.join(GOLD_DIR, "gold_customer_scores.csv")
    gold_df.to_csv(gold_path, index=False)

    log_step("Score all customers → Gold Layer", "Full dataset",
             f"{len(gold_df)} rows → {gold_path}",
             state={"gold_path": gold_path, "avg_churn_prob": float(all_proba.mean())})
    print(f"✅ Gold layer saved: {gold_path}")
    print(f"   Avg churn probability: {all_proba.mean():.4f}")
    print(f"   High/Critical risk customers: {(output_df['churn_tier'].isin(['High Risk','Critical Risk'])).sum()}")
except Exception as e:
    log_step("Score all customers", "", "", status="failure", error=e)
    raise


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 6. FEATURE IMPORTANCE (XGBoost only)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
if MODEL_TYPE == "XGBoost":
    fi = pd.DataFrame({
        "feature":   FEATURE_COLS,
        "importance": model.feature_importances_,
    }).sort_values("importance", ascending=False)
    fi_path = os.path.join(GOLD_DIR, "feature_importance.csv")
    fi.to_csv(fi_path, index=False)
    print("\nTop 10 Features:")
    print(fi.head(10).to_string(index=False))
    log_step("Export feature importance", "XGBoost model", f"Written to {fi_path}")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 7. EXPORT MODEL METRICS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
metrics = {
    "model_type": MODEL_TYPE,
    "roc_auc": round(auc, 4),
    "accuracy": round(report["accuracy"], 4),
    "precision_churn": round(report.get("1", {}).get("precision", 0), 4),
    "recall_churn": round(report.get("1", {}).get("recall", 0), 4),
    "f1_churn": round(report.get("1", {}).get("f1-score", 0), 4),
    "train_size": len(X_train),
    "test_size": len(X_test),
    "features_used": len(FEATURE_COLS),
    "scored_at": datetime.now().isoformat(),
}
metrics_path = os.path.join(GOLD_DIR, "model_metrics.json")
with open(metrics_path, "w") as f:
    json.dump(metrics, f, indent=2)

log_step("Export model metrics", "metrics dict", f"Written to {metrics_path}")
print(f"\n✅ Model metrics saved: {metrics_path}")
print(f"\n🎯 ML Pipeline complete. Model: {MODEL_TYPE}, AUC: {auc:.4f}")
