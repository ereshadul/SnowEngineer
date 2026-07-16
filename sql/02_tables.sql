USE DATABASE SNOWENGINEER;

-- Landing/staging: truncated and reloaded on every pipeline run.
CREATE TABLE IF NOT EXISTS STAGING.SALES_ORDERS_STAGING (
  order_id            VARCHAR,
  account_id          VARCHAR,
  product_id          VARCHAR,
  sales_rep           VARCHAR,
  order_date          DATE,
  quantity            NUMBER,
  unit_price_usd      NUMBER(12,2),
  total_amount_usd    NUMBER(14,2),
  order_status        VARCHAR,
  channel             VARCHAR,
  extract_batch_ts    TIMESTAMP_NTZ,
  _loaded_at          TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- LOADER_ROLE (created in 01_setup_azure_integration_and_stage.sql) needs
-- this to truncate + load staging from the ADF pipeline.
GRANT SELECT, INSERT, TRUNCATE ON TABLE STAGING.SALES_ORDERS_STAGING TO ROLE LOADER_ROLE;

-- Durable target table: the merge procedure upserts into this.
CREATE TABLE IF NOT EXISTS RAW.SALES_ORDERS (
  order_id            VARCHAR PRIMARY KEY,
  account_id          VARCHAR,
  product_id          VARCHAR,
  sales_rep           VARCHAR,
  order_date          DATE,
  quantity            NUMBER,
  unit_price_usd      NUMBER(12,2),
  total_amount_usd    NUMBER(14,2),
  order_status        VARCHAR,
  channel             VARCHAR,
  extract_batch_ts    TIMESTAMP_NTZ,
  _first_loaded_at    TIMESTAMP_NTZ,
  _last_updated_at    TIMESTAMP_NTZ
);

CREATE TABLE IF NOT EXISTS OPS.PIPELINE_RUN_LOG (
  run_id          NUMBER AUTOINCREMENT,
  pipeline_name   VARCHAR,
  run_status      VARCHAR,
  rows_merged     NUMBER,
  run_ts          TIMESTAMP_NTZ
);

CREATE TABLE IF NOT EXISTS RAW.ACCOUNTS (
  account_id          VARCHAR PRIMARY KEY,
  account_name        VARCHAR,
  industry             VARCHAR,
  region                VARCHAR,
  city                  VARCHAR,
  country               VARCHAR,
  annual_revenue_usd   NUMBER,
  employee_count       NUMBER,
  account_owner        VARCHAR,
  created_date          DATE,
  is_active             BOOLEAN
);

CREATE TABLE IF NOT EXISTS RAW.CONTACTS (
  contact_id     VARCHAR PRIMARY KEY,
  account_id     VARCHAR,
  first_name     VARCHAR,
  last_name      VARCHAR,
  title          VARCHAR,
  email          VARCHAR,
  phone          VARCHAR,
  is_primary     BOOLEAN
);

CREATE TABLE IF NOT EXISTS RAW.PRODUCTS (
  product_id        VARCHAR PRIMARY KEY,
  product_name      VARCHAR,
  category          VARCHAR,
  unit_price_usd    NUMBER(12,2),
  unit_of_measure   VARCHAR,
  is_discontinued   BOOLEAN
);
