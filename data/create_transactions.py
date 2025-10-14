# Databricks notebook source
# MAGIC %md
# MAGIC ## Get data

# COMMAND ----------

catalog = 'banco_brasil'
schema = 'mobile_banking'

# COMMAND ----------

import pandas as pd
import os

dfs = []
for file in os.listdir('transactions'):
  df = pd.read_csv(os.path.join('transactions', file))
  df['customer_id'] = file.split('.')[0]
  df['tr_timestamp'] = pd.to_datetime(df['tr_date'] + df['tr_time'], format='%Y-%m-%d%H:%M')
  df = df.drop(['tr_date', 'tr_time'], axis=1)
  df = df[['customer_id', 'tr_timestamp', 'tr_merchant', 'tr_amount', 'tr_mcc', 'tr_category']]
  dfs.append(df)
df = pd.concat(dfs)
df = spark.createDataFrame(df)
df.write.mode('overwrite').saveAsTable(f'{catalog}.{schema}.transactions')

# COMMAND ----------

from pyspark.sql import functions as F, Window as W

# 1) Parse timestamp, month, and split inflows/outflows
base = (
    df
      .withColumn("month", F.to_date(F.date_trunc("month", F.col("tr_timestamp"))))
      .withColumn("inflow",  F.when(F.col("tr_amount") < 0, -F.col("tr_amount")).otherwise(F.lit(0.0)))
      .withColumn("outflow", F.when(F.col("tr_amount") > 0,  F.col("tr_amount")).otherwise(F.lit(0.0)))
      .select("customer_id", "month", "inflow", "outflow")
)

# 2) Monthly per-customer aggregates
monthly = (
    base.groupBy("customer_id", "month")
        .agg(
            F.sum("inflow").alias("income"),
            F.sum("outflow").alias("outflows")
        )
        .withColumn("net", F.col("income") - F.col("outflows"))
)

# 3) Add month index and recent 3m rolling net per customer
win_cust = W.partitionBy("customer_id").orderBy("month")
monthly_idxed = (
    monthly
    .withColumn("month_idx", F.dense_rank().over(win_cust) - F.lit(1))
    .withColumn("recent_3m_avg_net", F.avg("net").over(win_cust.rowsBetween(-2, 0)))
)

# 4) Summary features per customer (IncomeTrendAnalyzer)
series_struct = F.struct(F.col("month").alias("month"), F.col("income").alias("income"))

income_trend_summary = (
    monthly_idxed.groupBy("customer_id")
    .agg(
        F.collect_list(series_struct).alias("monthly_income"), 
        F.avg("income").alias("avg_monthly_income"),
        F.expr("stddev_samp(income) / nullif(avg(income), 0)").alias("volatility_cv"),
        F.expr("regr_slope(income, month_idx)").alias("monthly_growth_slope"),
        F.avg("recent_3m_avg_net").alias("recent_3m_avg_net")
    )
    .withColumn(
        "trend",
        F.when(F.col("monthly_growth_slope") > 0, "growing")
         .when(F.col("monthly_growth_slope") < 0, "declining")
         .otherwise("flat")
    )
    .select(
        "customer_id",
        "monthly_income",
        "avg_monthly_income",
        "volatility_cv", 
        "monthly_growth_slope",
        "trend",
        "recent_3m_avg_net"
    )
)

income_trend_monthly = (
    monthly_idxed
    .select("customer_id","month","income","outflows","net","month_idx","recent_3m_avg_net")
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Create tables

# COMMAND ----------

sql(f"""
CREATE TABLE IF NOT EXISTS {catalog}.{schema}.income_trend_summary (
    customer_id STRING COMMENT 'Unique customer identifier',
    monthly_income ARRAY<STRUCT<month: DATE, income: DOUBLE>> COMMENT 'Array of monthly income values with corresponding month',
    avg_monthly_income DOUBLE COMMENT 'Average monthly income across all months observed',
    volatility_cv DOUBLE COMMENT 'Coefficient of variation (stddev / mean) of monthly income as a stability indicator',
    monthly_growth_slope DOUBLE COMMENT 'Slope of monthly income trend estimated using regression over time index',
    trend STRING COMMENT 'Derived categorical trend: growing, flat, or declining',
    recent_3m_avg_net DOUBLE COMMENT 'Average net cash flow (income minus outflows) over the most recent 3 months'
)
COMMENT 'Summary income trend features per customer, used to evaluate income stability and growth for credit decisioning'
""")

# COMMAND ----------

sql(f"""
CREATE TABLE IF NOT EXISTS {catalog}.{schema}.income_trend_monthly (
    customer_id STRING COMMENT 'Unique customer identifier',
    month DATE COMMENT 'Month bucket for the transaction aggregation',
    income DOUBLE COMMENT 'Total inflows (income) for the month',
    outflows DOUBLE COMMENT 'Total outflows (spend) for the month',
    net DOUBLE COMMENT 'Net cash flow (income minus outflows) for the month',
    month_idx INT COMMENT 'Sequential index of the month for trend calculations',
    recent_3m_avg_net DOUBLE COMMENT 'Rolling 3-month average net cash flow as of this month'
)
COMMENT 'Monthly income and outflow aggregates per customer, providing time series detail for income trend analysis'
""")

# COMMAND ----------

income_trend_summary.write.mode('overwrite').saveAsTable(f'{catalog}.{schema}.income_trend_summary')
income_trend_monthly.write.mode('overwrite').saveAsTable(f'{catalog}.{schema}.income_trend_monthly')

# COMMAND ----------

# MAGIC %md
# MAGIC ## Build functions

# COMMAND ----------

sql(f"""CREATE OR REPLACE FUNCTION {catalog}.{schema}.get_income_trend_summary(customer_identifier STRING)
RETURNS STRING
LANGUAGE SQL
COMMENT 'Per-customer precomputed income trend summary for fast decisioning. Analyzes transaction history to detect income inflows (salary, freelance, gig payouts). Identifies whether income is stable, growing, or declining, and measures volatility. Use when you need a quick, per-customer snapshot to drive the decision narrative (approve / counter / decline) without plotting or deep drilldowns. Ideal for affordability checks, trend direction, and one-shot explanations'
RETURN SELECT 
TO_JSON(STRUCT(
  monthly_income AS month_over_month,
  avg_monthly_income,
  volatility_cv,
  monthly_growth_slope,
  trend,
  recent_3m_avg_net
))
FROM {catalog}.{schema}.income_trend_summary
WHERE customer_id = customer_identifier
LIMIT 1""")

# COMMAND ----------

sql(f"""CREATE OR REPLACE FUNCTION {catalog}.{schema}.get_income_trend_monthly(customer_identifier STRING)
RETURNS STRING
LANGUAGE SQL
COMMENT 'Per-customer monthly time series for drilldowns and explanations. Analyzes month over month transaction to detect income inflows (salary, freelance, gig payouts). Identifies whether income is stable, growing, or declining, and measures volatility. Use when you need time-series detail for charts, anomaly checks, or to explain inflection points (e.g., “temporary stress” vs “structural growth”). Ideal for drilldowns and explanations.'
RETURN SELECT 
TO_JSON(COLLECT_LIST(STRUCT(
  month,
  income,
  outflows,
  net,
  recent_3m_avg_net
)))
FROM {catalog}.{schema}.income_trend_monthly
WHERE customer_id = customer_identifier
GROUP BY ALL""")

# COMMAND ----------

