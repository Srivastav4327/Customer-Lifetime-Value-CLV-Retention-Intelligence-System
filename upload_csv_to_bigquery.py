"""
Upload all CSV files from data/raw and data/gold into Google BigQuery.
Dataset: clv_projects
Project: customer-lifetime-value-493309

Tables are named:
  raw_<filename>  (from data/raw)
  gold_<filename> (from data/gold)

Usage:
    python upload_csv_to_bigquery.py          # Upload all files
    python upload_csv_to_bigquery.py --dry-run # Preview without uploading
"""

import os
import sys
import re
import argparse
import pandas as pd
from google.cloud import bigquery
from google.cloud.bigquery import LoadJobConfig, WriteDisposition

# ─── Configuration ────────────────────────────────────────────────────────────
PROJECT_ID   = "customer-lifetime-value-493309"
DATASET_NAME = "clv_projects"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# (folder_path, table_prefix)  — prefix avoids name collisions between raw/gold
FOLDER_CONFIG = [
    (os.path.join(BASE_DIR, "data", "raw"),  "raw"),
    (os.path.join(BASE_DIR, "data", "gold"), "gold"),
]
# ──────────────────────────────────────────────────────────────────────────────


def clean_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Lowercase column names and replace any non-alphanumeric chars with '_'."""
    df.columns = [
        re.sub(r"[^a-z0-9]+", "_", col.strip().lower()).strip("_")
        for col in df.columns
    ]
    return df


def upload_csv(client: bigquery.Client, file_path: str, table_name: str, dry_run: bool) -> bool:
    """Read a CSV and upload it to BigQuery. Returns True on success."""
    try:
        df = pd.read_csv(file_path)
        df = clean_column_names(df)

        table_id = f"{PROJECT_ID}.{DATASET_NAME}.{table_name}"
        rows, cols = df.shape

        if dry_run:
            print(f"  [DRY-RUN] Would upload: {os.path.basename(file_path)}")
            print(f"            -> {table_id}  ({rows} rows x {cols} cols)")
            return True

        job_config = LoadJobConfig(
            autodetect=True,
            write_disposition=WriteDisposition.WRITE_TRUNCATE,
        )

        job = client.load_table_from_dataframe(df, table_id, job_config=job_config)
        job.result()  # blocks until complete

        print(f"  [OK] {os.path.basename(file_path):45s} -> {table_id}  ({rows} rows)")
        return True

    except Exception as exc:
        print(f"  [FAIL] {os.path.basename(file_path)}")
        print(f"         Error : {exc}")
        return False


def ensure_dataset_exists(client: bigquery.Client, dry_run: bool) -> None:
    """Create the BigQuery dataset if it doesn't already exist."""
    dataset_ref = f"{PROJECT_ID}.{DATASET_NAME}"
    if dry_run:
        print(f"[DRY-RUN] Would ensure dataset: {dataset_ref}\n")
        return
    try:
        client.get_dataset(dataset_ref)
        print(f"[DATASET] Already exists: {dataset_ref}")
    except Exception:
        dataset = bigquery.Dataset(dataset_ref)
        dataset.location = "US"
        client.create_dataset(dataset, exists_ok=True)
        print(f"[DATASET] Created: {dataset_ref}")


def main(dry_run: bool = False) -> None:
    print("=" * 60)
    print("  BigQuery CSV Upload — CLV Projects")
    print("=" * 60)
    if dry_run:
        print("  MODE: DRY-RUN (no data will be uploaded)\n")

    client = bigquery.Client(project=PROJECT_ID) if not dry_run else None
    if not dry_run:
        ensure_dataset_exists(client, dry_run=False)
    else:
        ensure_dataset_exists(None, dry_run=True)

    successes, failures = 0, 0

    for folder_path, prefix in FOLDER_CONFIG:
        if not os.path.isdir(folder_path):
            print(f"\n[WARN] Folder not found, skipping: {folder_path}")
            continue

        csv_files = sorted(f for f in os.listdir(folder_path) if f.endswith(".csv"))
        if not csv_files:
            print(f"\n[WARN] No CSV files in: {folder_path}")
            continue

        print(f"\n[FOLDER] {folder_path}  ({len(csv_files)} CSV files)")
        print("-" * 60)

        for file_name in csv_files:
            file_path  = os.path.join(folder_path, file_name)
            base_name  = os.path.splitext(file_name)[0]
            table_name = f"{prefix}_{base_name}"
            # Sanitise: replace spaces/dashes with underscores
            table_name = re.sub(r"[^a-z0-9_]", "_", table_name.lower())

            ok = upload_csv(client, file_path, table_name, dry_run)
            if ok:
                successes += 1
            else:
                failures += 1

    print("\n" + "=" * 60)
    print(f"  Summary : {successes} uploaded, {failures} failed")
    print("=" * 60)
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Upload CSVs to BigQuery")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview what would be uploaded without actually uploading.",
    )
    args = parser.parse_args()
    main(dry_run=args.dry_run)