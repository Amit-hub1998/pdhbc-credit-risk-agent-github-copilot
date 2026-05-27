"""
PDHBC Credit Risk Pipeline — Pandas Implementation
====================================================

This script implements the full pipeline transformation in Pandas, reading
from the CSV files in ../data/ and producing the final output dataset.

This file serves THREE purposes:
  1. Executable reference — run it (`python pipeline_pandas.py`) to see the
     actual pipeline output produced from the dummy data.
  2. Source of truth for the transformation logic — when documentation and
     code conflict, this code is the truth.
  3. RAG input for Copilot — when asked "why is X null for relationship Y?",
     Copilot can trace through this code step by step to verify behavior.

This mirrors the PySpark production code (see pipeline_pyspark.py for the
production version that runs on the HSBC Hadoop cluster).

Pipeline summary:
  credit_applications
    --> filter app_status='A'
    --> exclude app_proposal_type='CN'
    --> pick MAX(app_approval_dt) per relationship_id
    --> INNER JOIN basic_details   (on relationship_id + credit_proposal_serial_no)
    --> LEFT  JOIN multi_ratings   (on relationship_id + customer_id + credit_proposal_serial_no)
    --> LEFT  JOIN downstream      (on relationship_id + customer_id, no serial)
    --> COALESCE multi_ratings over basic_details for final_crr, final_pd, internal_score_card
    --> emit crr_source flag (multi_ratings / basic_details / MISSING)
"""

import os
from pathlib import Path

import pandas as pd

# -------------------------------------------------------------------
# Paths
# -------------------------------------------------------------------
SCRIPT_DIR = Path(__file__).parent
DATA_DIR = SCRIPT_DIR.parent / "data"

# -------------------------------------------------------------------
# Step 0: Load source data
# -------------------------------------------------------------------
# All ID columns are read as strings to preserve leading zeros and the
# 'FR' prefix on French relationship_ids.
str_cols = {
    "relationship_id": str,
    "customer_id": str,
    "credit_proposal_serial_no": str,
}

credit_applications = pd.read_csv(DATA_DIR / "credit_applications.csv", dtype=str_cols)
basic_details = pd.read_csv(DATA_DIR / "basic_details.csv", dtype=str_cols)
multi_ratings = pd.read_csv(DATA_DIR / "multi_ratings.csv", dtype=str_cols)
downstream = pd.read_csv(DATA_DIR / "downstream.csv", dtype=str_cols)

# -------------------------------------------------------------------
# Step 1: Parse dates (DD-MM-YYYY format, dayfirst)
# -------------------------------------------------------------------
credit_applications["app_approval_dt"] = pd.to_datetime(
    credit_applications["app_approval_dt"],
    dayfirst=True,
    format="%d-%m-%Y",
    errors="coerce",
)

# -------------------------------------------------------------------
# Step 2: Apply credit_applications filters
# -------------------------------------------------------------------
# Filter 1: only Approved status
ca_filtered = credit_applications[credit_applications["app_status"] == "A"].copy()

# Filter 3: exclude Change-in-terms proposals
# (applied BEFORE MAX so that a newer CN doesn't shadow a valid older RN/NL)
ca_filtered = ca_filtered[ca_filtered["app_proposal_type"] != "CN"].copy()

# Filter 2: pick latest proposal per relationship_id
# (MAX app_approval_dt within each relationship_id)
latest_idx = ca_filtered.groupby("relationship_id")["app_approval_dt"].idxmax()
ca_filtered = ca_filtered.loc[latest_idx].reset_index(drop=True)

# -------------------------------------------------------------------
# Step 3: INNER JOIN basic_details
#   on relationship_id + credit_proposal_serial_no
#   brings in: customer_id, final_crr_basic_details, final_pd_basic_details,
#              internal_score_card_basic_details
# -------------------------------------------------------------------
step_a = ca_filtered.merge(
    basic_details,
    on=["relationship_id", "credit_proposal_serial_no"],
    how="inner",
)

# -------------------------------------------------------------------
# Step 4: LEFT JOIN multi_ratings
#   on relationship_id + customer_id + credit_proposal_serial_no
#   brings in: final_crr_multi_ratings, final_pd_multi_ratings,
#              internal_score_card_multi_ratings
# CRITICAL: this is LEFT JOIN — rows are NEVER dropped because multi_ratings
# is missing. Missing rows simply result in NaN for the multi_ratings cols.
# -------------------------------------------------------------------
step_b = step_a.merge(
    multi_ratings,
    on=["relationship_id", "customer_id", "credit_proposal_serial_no"],
    how="left",
)

# -------------------------------------------------------------------
# Step 5: LEFT JOIN downstream
#   on relationship_id + customer_id ONLY (no serial — customer-level join)
#   brings in: local_customer_id
# -------------------------------------------------------------------
step_c = step_b.merge(
    downstream,
    on=["relationship_id", "customer_id"],
    how="left",
)

# -------------------------------------------------------------------
# Step 6: COALESCE resolution
#   final_crr           = multi_ratings, fallback to basic_details
#   final_pd            = multi_ratings, fallback to basic_details
#   internal_score_card = multi_ratings, fallback to basic_details
# -------------------------------------------------------------------
step_c["final_crr"] = step_c["final_crr_multi_ratings"].fillna(
    step_c["final_crr_basic_details"]
)
step_c["final_pd"] = step_c["final_pd_multi_ratings"].fillna(
    step_c["final_pd_basic_details"]
)
step_c["internal_score_card"] = step_c["internal_score_card_multi_ratings"].fillna(
    step_c["internal_score_card_basic_details"]
)

# -------------------------------------------------------------------
# Step 7: crr_source traceability flag
#   - 'multi_ratings'  if MR was present
#   - 'basic_details'  if MR absent but BD present
#   - 'MISSING'        if both absent
# -------------------------------------------------------------------
def _crr_source(row):
    if pd.notna(row["final_crr_multi_ratings"]):
        return "multi_ratings"
    if pd.notna(row["final_crr_basic_details"]):
        return "basic_details"
    return "MISSING"


step_c["crr_source"] = step_c.apply(_crr_source, axis=1)

# -------------------------------------------------------------------
# Final output column ordering
# -------------------------------------------------------------------
output_cols = [
    "relationship_id",
    "customer_id",
    "credit_proposal_serial_no",
    "app_status",
    "app_proposal_type",
    "app_approval_dt",
    "final_crr",
    "final_pd",
    "internal_score_card",
    "crr_source",
    # raw audit columns retained for traceability
    "final_crr_basic_details",
    "final_pd_basic_details",
    "internal_score_card_basic_details",
    "final_crr_multi_ratings",
    "final_pd_multi_ratings",
    "internal_score_card_multi_ratings",
    "local_customer_id",
]

final_output = step_c[output_cols].sort_values("relationship_id").reset_index(drop=True)
final_output.to_csv("final_cda2.csv", index=False)
# -------------------------------------------------------------------
# Print result
# -------------------------------------------------------------------
if __name__ == "__main__":
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 220)

    print("=" * 80)
    print("FINAL OUTPUT — Credit Risk Pipeline")
    print("=" * 80)
    print(final_output.to_string(index=False))
    print()
    print(f"Total rows in final output: {len(final_output)}")
    print()
    print("crr_source distribution:")
    print(final_output["crr_source"].value_counts().to_string())
    print()
    print("Rows with final_crr = NULL:")
    null_rows = final_output[final_output["final_crr"].isna()][
        ["relationship_id", "credit_proposal_serial_no", "crr_source"]
    ]
    print(null_rows.to_string(index=False) if len(null_rows) else "  (none)")
    print()
    print("Rows with local_customer_id = NULL:")
    no_local = final_output[final_output["local_customer_id"].isna()][
        ["relationship_id", "credit_proposal_serial_no"]
    ]
    print(no_local.to_string(index=False) if len(no_local) else "  (none)")
    print()
    print("Relationships filtered OUT (in credit_applications but not in output):")
    all_rels = set(credit_applications["relationship_id"])
    output_rels = set(final_output["relationship_id"])
    missing = all_rels - output_rels
    for rel in sorted(missing):
        reasons = credit_applications[credit_applications["relationship_id"] == rel][
            ["credit_proposal_serial_no", "app_status", "app_proposal_type", "app_approval_dt"]
        ]
        print(f"  {rel}:")
        print(reasons.to_string(index=False))
