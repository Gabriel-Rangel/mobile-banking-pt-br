# Databricks notebook source
# MAGIC %md
# MAGIC ## Get data

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

catalog = 'banco_brasil'
schema = 'mobile_banking'

# COMMAND ----------

def bureau_profile_reader(customer_id: str, report: dict) -> dict:

    from datetime import date

    tl = report.get("trade_lines", [])
    inq = report.get("inquiries", [])
    rd  = report["header"]["report_date"]

    total_limits   = sum(t.get("credit_limit", 0) for t in tl)
    total_balances = sum(t.get("current_balance", 0) for t in tl)
    util_pct = round(100 * total_balances / total_limits, 1) if total_limits else None

    # per-line utils
    per_line = [{
        "creditor_name": t.get("creditor_name"),
        "credit_limit": t.get("credit_limit"),
        "current_balance": float(t.get("current_balance", 0.0)),
        "utilization_pct": round(100 * t.get("current_balance", 0) / t["credit_limit"], 1) if t.get("credit_limit") else None,
        "date_opened": date.fromisoformat(t.get("date_opened")),
        "payment_status": t.get("payment_status"),
        "months_reviewed": t.get("months_reviewed"),
    } for t in tl]

    # simple depth & flags (replace with exact month diffs if needed)
    num_trades = len(tl)
    avg_age = sum(t.get("months_reviewed") for t in tl) / num_trades if num_trades else 0
    oldest_age = max((t.get("months_reviewed") for t in tl), default=0)
    thin_file = (num_trades < 4) or (avg_age < 36)

    # inquiries
    last_12m = len(inq)  # simplify; compute windows by date if needed
    last_6m  = 0         # compute by date if needed
    last_24m = len(inq)

    return {
      "customer_id": customer_id,
      "as_of": rd,
      "scores": report.get("credit_score"),
      "revolving": {"total_limits": total_limits, "total_balances": total_balances, "utilization_pct": util_pct, "per_line": per_line},
      "depth": {"num_trades_open": num_trades, "oldest_account_age_months": oldest_age, "avg_account_age_months": avg_age, "thin_file_flag": thin_file},
      "payment_behavior": {"on_time_ratio": 1.0, "months_reviewed_total": sum(t["months_reviewed"] for t in tl), "months_since_last_delinquency": None},
      "inquiries": {"last_6m": last_6m, "last_12m": last_12m, "last_24m": last_24m, "recent_creditors": [i["creditor_name"] for i in inq]},
      "adverse": {"has_collections": False, "has_public_records": False, "notes": []},
      "policy_signals": {
        "util_bucket": "30-49%" if util_pct and 30 <= util_pct < 50 else "<30%" if util_pct and util_pct < 30 else "50%+",
        "high_util_flag": bool(util_pct and util_pct >= 50),
        "inquiries_12m_flag": last_12m > 2,
        "clean_history_flag": True
      }
    }

# COMMAND ----------

import pandas as pd
import os
import json

profiles = []
for file in os.listdir('credit_reports'):
  with open(os.path.join('credit_reports', file)) as f:
    if file.endswith('.json'):
      print(file)
      customer_id = file.split('.')[0].split('_')[0]
      report = json.loads(f.read())
      profile = bureau_profile_reader(customer_id, report)
      profiles.append(profile)

# COMMAND ----------

from datetime import date

summary_df = []
for profile in profiles:
  summary_df.append(
  {
    "customer_id": profile["customer_id"],
    "report_date": date.fromisoformat(profile["as_of"]),
    "fico_score_8": profile["scores"]["fico_score_8"],
    "vantage_score_4": profile["scores"]["vantage_score_4"],
    "score_factors": profile["scores"]["score_factors"],
    "total_limits": profile["revolving"]["total_limits"],
    "total_balances": profile["revolving"]["total_balances"],
    "utilization_pct": profile["revolving"]["utilization_pct"],
    "num_trades_open": profile["depth"]["num_trades_open"],
    "oldest_account_age_months": profile["depth"]["oldest_account_age_months"],
    "avg_account_age_months": profile["depth"]["avg_account_age_months"],
    "thin_file_flag": profile["depth"]["thin_file_flag"],
    "on_time_ratio": profile["payment_behavior"]["on_time_ratio"],
    "months_reviewed_total": profile["payment_behavior"]["months_reviewed_total"],
    "months_since_last_delinquency": profile["payment_behavior"]["months_since_last_delinquency"],
    "inquiries_last_6m": profile["inquiries"]["last_6m"],
    "inquiries_last_12m": profile["inquiries"]["last_12m"],
    "inquiries_last_24m": profile["inquiries"]["last_24m"],
    "recent_creditors": profile["inquiries"]["recent_creditors"],
    "has_collections": profile["adverse"]["has_collections"],
    "has_public_records": profile["adverse"]["has_public_records"],
    "adverse_notes": profile["adverse"]["notes"],
    "util_bucket": profile["policy_signals"]["util_bucket"],
    "high_util_flag": profile["policy_signals"]["high_util_flag"],
    "inquiries_12m_flag": profile["policy_signals"]["inquiries_12m_flag"],
    "clean_history_flag": profile["policy_signals"]["clean_history_flag"]
}
)
  
summary_df = pd.DataFrame(summary_df)
summary_df = spark.createDataFrame(summary_df)
from pyspark.sql import functions as F
summary_df = summary_df.withColumn('adverse_notes', F.col('adverse_notes').cast("array<string>"))
display(summary_df)

# COMMAND ----------

from datetime import date
tradelines_df = []
profile = profiles[0]
for profile in profiles:
  for tl in profile["revolving"]["per_line"]:
    tradelines_df.append({
      "customer_id": profile["customer_id"],
      "report_date": date.fromisoformat(profile["as_of"]),
      **tl
    })

tradelines_df = pd.DataFrame(tradelines_df)
tradelines_df = spark.createDataFrame(tradelines_df)
display(tradelines_df)

# COMMAND ----------

inquiries_df = []
for profile in profiles:
  for inq in report["inquiries"]:
    inquiries_df.append(
      {
          "customer_id": profile["customer_id"],
          "report_date": date.fromisoformat(profile["as_of"]),
          **inq
      }
  )

inquiries_df = pd.DataFrame(inquiries_df)
inquiries_df = spark.createDataFrame(inquiries_df)
inquiries_df = inquiries_df.withColumn("inquiry_date", F.to_date(F.col("inquiry_date")))
display(inquiries_df)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Create tables

# COMMAND ----------

sql(f"""
    CREATE OR REPLACE TABLE {catalog}.{schema}.credit_reports_summary (
    customer_id STRING COMMENT 'Unique customer identifier',
    report_date DATE COMMENT 'Date the bureau report was generated',
    fico_score_8 BIGINT COMMENT 'FICO Score 8 value',
    vantage_score_4 BIGINT COMMENT 'VantageScore 4.0 value',
    score_factors ARRAY<STRING> COMMENT 'List of bureau-provided score factors/reasons',
    total_limits BIGINT COMMENT 'Sum of revolving credit limits across all tradelines',
    total_balances BIGINT COMMENT 'Sum of revolving balances across all tradelines',
    utilization_pct DOUBLE COMMENT 'Aggregate revolving utilization percentage',
    num_trades_open BIGINT COMMENT 'Number of open tradelines in report',
    oldest_account_age_months BIGINT COMMENT 'Age in months of the oldest open tradeline',
    avg_account_age_months DOUBLE COMMENT 'Average age in months across all tradelines',
    thin_file_flag BOOLEAN COMMENT 'Flag indicating thin file (few trades or short history)',
    on_time_ratio DOUBLE COMMENT 'Ratio of on-time to total payments across tradelines',
    months_reviewed_total BIGINT COMMENT 'Sum of months reviewed across tradelines',
    months_since_last_delinquency BIGINT COMMENT 'Months since most recent delinquency, null if none',
    inquiries_last_6m BIGINT COMMENT 'Count of hard inquiries in the past 6 months',
    inquiries_last_12m BIGINT COMMENT 'Count of hard inquiries in the past 12 months',
    inquiries_last_24m BIGINT COMMENT 'Count of hard inquiries in the past 24 months',
    recent_creditors ARRAY<STRING> COMMENT 'List of creditors from most recent inquiries',
    has_collections BOOLEAN COMMENT 'Flag for presence of collections',
    has_public_records BOOLEAN COMMENT 'Flag for presence of public records',
    adverse_notes ARRAY<STRING> COMMENT 'Notes regarding adverse findings',
    util_bucket STRING COMMENT 'Policy bucket for utilization (e.g., <10%, 10–29%, 30–49%)',
    high_util_flag BOOLEAN COMMENT 'Flag if utilization ≥ 50%',
    inquiries_12m_flag BOOLEAN COMMENT 'Flag if number of inquiries in 12 months is above threshold',
    clean_history_flag BOOLEAN COMMENT 'Flag if no derogatories and strong on-time history'
)
COMMENT 'Bureau profile summary per customer per report date, containing scores, utilization, depth, inquiries, and policy signals'
""")

# COMMAND ----------

sql(f"""
    CREATE OR REPLACE TABLE {catalog}.{schema}.credit_reports_tradelines (
    customer_id STRING COMMENT 'Unique customer identifier',
    report_date DATE COMMENT 'Date the bureau report was generated',
    creditor_name STRING COMMENT 'Name of the creditor (bank, issuer)',
    date_opened DATE COMMENT 'Date the account was opened',
    credit_limit DOUBLE COMMENT 'Credit limit for the account',
    current_balance DOUBLE COMMENT 'Current outstanding balance',
    utilization_pct DOUBLE COMMENT 'Balance / limit utilization percentage for the account',
    payment_status STRING COMMENT 'Current payment status (e.g., Current, Delinquent)',
    months_reviewed BIGINT COMMENT 'Number of months the account has been reported/reviewed'
)
COMMENT 'Bureau tradelines detail table, one row per account per report date, including utilization, balance, and payment status'""")

# COMMAND ----------

sql(f"""
    CREATE OR REPLACE TABLE {catalog}.{schema}.credit_reports_inquiries (
    customer_id STRING COMMENT 'Unique customer identifier',
    report_date DATE COMMENT 'Date the bureau report was generated',
    inquiry_date DATE COMMENT 'Date of the inquiry',
    creditor_name STRING COMMENT 'Name of the creditor making the inquiry',
    inquiry_type STRING COMMENT 'Type of inquiry (Hard or Soft)'
)
COMMENT 'Bureau inquiries detail table, one row per inquiry per report date, including date, creditor, and type'
""")

# COMMAND ----------

summary_df.write.mode('overwrite').saveAsTable(f'{catalog}.{schema}.credit_reports_summary')
tradelines_df.write.mode('overwrite').saveAsTable(f'{catalog}.{schema}.credit_reports_tradelines')
inquiries_df.write.mode('overwrite').saveAsTable(f'{catalog}.{schema}.credit_reports_inquiries')

# COMMAND ----------

# MAGIC %md
# MAGIC ## Build functions

# COMMAND ----------

sql(f"""
CREATE OR REPLACE FUNCTION {catalog}.{schema}.get_credit_reports_summary(customer_identifier STRING)
RETURNS STRING
LANGUAGE SQL
COMMENT 'Provides a fast, precomputed snapshot of bureau credit report information for a customer. Returns one row per customer_id and report_date from summary table. Designed for quick decisioning without needing to drill into detailed tradelines or inquiry logs.'
RETURN SELECT 
TO_JSON(STRUCT(*))
FROM {catalog}.{schema}.credit_reports_summary
WHERE customer_id = customer_identifier
LIMIT 1""")

# COMMAND ----------

sql(f"""
CREATE OR REPLACE FUNCTION {catalog}.{schema}.get_credit_reports_tradelines(customer_identifier STRING)
RETURNS STRING
LANGUAGE SQL
COMMENT 'Provides per-tradeline details from a customer’s bureau credit report. Returns one row per account from the dbx_demo.bureau_tradelines table for a given customer_id. Use this tool when reasoning about account-level utilization, balances, and payment history rather than aggregate scores'
RETURN SELECT 
TO_JSON(COLLECT_LIST(STRUCT(
  date_opened,
  creditor_name,
  credit_limit,
  current_balance,
  utilization_pct,
  payment_status,
  months_reviewed
)))
FROM {catalog}.{schema}.credit_reports_tradelines
WHERE customer_id = customer_identifier
GROUP BY ALL
LIMIT 1
""")

# COMMAND ----------

sql(f"""
CREATE OR REPLACE FUNCTION {catalog}.{schema}.get_credit_reports_inquiries(customer_identifier STRING)
RETURNS STRING
LANGUAGE SQL
COMMENT 'Provides inquiry-level details from a customer’s bureau credit report. Returns one row per inquiry from the dbx_demo.bureau_inquiries table for a given customer_id. Use this tool when evaluating recent credit-seeking activity (e.g., shopping for new credit cards, loans, or apartments).'
RETURN SELECT 
TO_JSON(COLLECT_LIST(STRUCT(
  inquiry_date,
  inquiry_type,
  creditor_name
)))
FROM {catalog}.{schema}.credit_reports_inquiries
WHERE customer_id = customer_identifier
GROUP BY ALL
LIMIT 1
""")

# COMMAND ----------

