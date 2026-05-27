"""
PDHBC Credit Risk Pipeline — PySpark Reference Implementation
================================================================

This file is the PRODUCTION-SHAPE reference of the pipeline as it runs on the
HSBC Hadoop cluster via Jupyter Notebook in the Citrix environment.

It is NOT executed by this POC (the POC uses Pandas — see pipeline_pandas.py).
It is included as RAG context so Copilot understands what the real production
transformation looks like when answering questions like:

  "How is final_crr calculated in production?"
  "What PySpark function is used to apply the COALESCE?"
  "Show me the join order in the production pipeline."

The Pandas implementation in pipeline_pandas.py produces IDENTICAL results to
this PySpark logic when run against the same source data.
"""

# NOTE: This file is illustrative only. It will not run without a Spark session
# and the production Hadoop tables. Treat it as documentation in code form.

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import StringType

spark = SparkSession.builder.appName("PDHBC_CreditRisk").getOrCreate()

# -------------------------------------------------------------------
# Step 0: Read source tables from Hive / Hadoop
# -------------------------------------------------------------------
credit_applications = spark.read.table("risk_db.credit_applications")
basic_details = spark.read.table("risk_db.basic_details")
multi_ratings = spark.read.table("risk_db.multi_ratings")
downstream = spark.read.table("risk_db.downstream")

# -------------------------------------------------------------------
# Step 1: Parse app_approval_dt (DD-MM-YYYY)
# -------------------------------------------------------------------
credit_applications = credit_applications.withColumn(
    "app_approval_dt",
    F.to_date(F.col("app_approval_dt"), "dd-MM-yyyy"),
)

# -------------------------------------------------------------------
# Step 2: Apply credit_applications filters
# -------------------------------------------------------------------

# Filter 1: status = 'A'
ca_filtered = credit_applications.filter(F.col("app_status") == "A")

# Filter 3: exclude CN (applied before MAX to avoid CN-shadows-RN cases)
ca_filtered = ca_filtered.filter(F.col("app_proposal_type") != "CN")

# Filter 2: MAX(app_approval_dt) per relationship_id
# Use a window function to pick the latest row per partition
from pyspark.sql.window import Window

w = Window.partitionBy("relationship_id").orderBy(F.col("app_approval_dt").desc())

ca_filtered = (
    ca_filtered
    .withColumn("rn", F.row_number().over(w))
    .filter(F.col("rn") == 1)
    .drop("rn")
)

# -------------------------------------------------------------------
# Step 3: INNER JOIN basic_details
#   on relationship_id + credit_proposal_serial_no
# -------------------------------------------------------------------
step_a = ca_filtered.join(
    basic_details,
    on=["relationship_id", "credit_proposal_serial_no"],
    how="inner",
)

# -------------------------------------------------------------------
# Step 4: LEFT JOIN multi_ratings
#   on relationship_id + customer_id + credit_proposal_serial_no
#
# CRITICAL: LEFT JOIN — never drops rows. Missing multi_ratings rows produce
# NULL in the multi_ratings columns, NOT a dropped record.
# -------------------------------------------------------------------
step_b = step_a.join(
    multi_ratings,
    on=["relationship_id", "customer_id", "credit_proposal_serial_no"],
    how="left",
)

# -------------------------------------------------------------------
# Step 5: LEFT JOIN downstream (customer-level join, no serial)
# -------------------------------------------------------------------
step_c = step_b.join(
    downstream,
    on=["relationship_id", "customer_id"],
    how="left",
)

# -------------------------------------------------------------------
# Step 6: COALESCE resolution
#   multi_ratings takes precedence; basic_details is the fallback
# -------------------------------------------------------------------
step_c = (
    step_c
    .withColumn("final_crr", F.coalesce(F.col("final_crr_multi_ratings"), F.col("final_crr_basic_details")))
    .withColumn("final_pd",  F.coalesce(F.col("final_pd_multi_ratings"),  F.col("final_pd_basic_details")))
    .withColumn("internal_score_card", F.coalesce(F.col("internal_score_card_multi_ratings"), F.col("internal_score_card_basic_details")))
)

# -------------------------------------------------------------------
# Step 7: crr_source traceability flag
# -------------------------------------------------------------------
step_c = step_c.withColumn(
    "crr_source",
    F.when(F.col("final_crr_multi_ratings").isNotNull(), F.lit("multi_ratings"))
     .when(F.col("final_crr_basic_details").isNotNull(), F.lit("basic_details"))
     .otherwise(F.lit("MISSING")),
)

# -------------------------------------------------------------------
# Final select — column ordering matches the BRD Final Output spec
# -------------------------------------------------------------------
final_output = step_c.select(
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
    "final_crr_basic_details",
    "final_pd_basic_details",
    "internal_score_card_basic_details",
    "final_crr_multi_ratings",
    "final_pd_multi_ratings",
    "internal_score_card_multi_ratings",
    "local_customer_id",
)

# Write to the Hadoop output table
final_output.write.mode("overwrite").saveAsTable("risk_db.credit_risk_final_output")
