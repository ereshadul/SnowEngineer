-- =====================================================================
-- SnowEngineer: Azure -> Snowflake ingestion setup
-- Run as SECURITYADMIN/ACCOUNTADMIN once per environment.
-- =====================================================================

CREATE DATABASE IF NOT EXISTS SNOWENGINEER;
CREATE SCHEMA IF NOT EXISTS SNOWENGINEER.RAW;
CREATE SCHEMA IF NOT EXISTS SNOWENGINEER.STAGING;
CREATE SCHEMA IF NOT EXISTS SNOWENGINEER.OPS;

-- =====================================================================
-- Warehouse + role for ADF's Snowflake connection (referenced by
-- pipeline/adf/linked_services_and_datasets.json as warehouse=LOAD_WH,
-- role=LOADER_ROLE -- neither exists until this block runs).
-- =====================================================================
CREATE WAREHOUSE IF NOT EXISTS LOAD_WH
  WAREHOUSE_SIZE = 'XSMALL'
  AUTO_SUSPEND = 60
  AUTO_RESUME = TRUE;

CREATE ROLE IF NOT EXISTS LOADER_ROLE;
GRANT USAGE ON WAREHOUSE LOAD_WH TO ROLE LOADER_ROLE;
GRANT ALL PRIVILEGES ON DATABASE SNOWENGINEER TO ROLE LOADER_ROLE;
GRANT USAGE ON SCHEMA SNOWENGINEER.STAGING TO ROLE LOADER_ROLE;
GRANT USAGE ON SCHEMA SNOWENGINEER.RAW TO ROLE LOADER_ROLE;
-- Note: LOADER_ROLE also needs privileges on STAGING.SALES_ORDERS_STAGING --
-- granted at the end of 02_tables.sql, once that table exists.

-- Service user ADF authenticates as (password comes from the Key Vault
-- secret "snowflake-loader-password" referenced in LS_Snowflake -- set
-- the same value here after creating it in Key Vault).
CREATE USER IF NOT EXISTS ADF_LOADER_SVC
  PASSWORD = '<set-to-match-keyvault-secret-snowflake-loader-password>'
  DEFAULT_ROLE = LOADER_ROLE
  DEFAULT_WAREHOUSE = LOAD_WH
  MUST_CHANGE_PASSWORD = FALSE;
GRANT ROLE LOADER_ROLE TO USER ADF_LOADER_SVC;
-- Note: LOADER_ROLE also needs USAGE on the merge procedure -- granted at
-- the end of 03_merge_procedure.sql, once the procedure exists.

-- Storage integration: lets Snowflake assume an identity against your
-- Azure Blob container without embedding SAS tokens in the stage DDL.
CREATE STORAGE INTEGRATION IF NOT EXISTS SNOWENGINEER_AZURE_INT
  TYPE = EXTERNAL_STAGE
  STORAGE_PROVIDER = 'AZURE'
  ENABLED = TRUE
  AZURE_TENANT_ID = '66a09f8b-6539-423c-9566-3cb7ab6f5696'
  STORAGE_ALLOWED_LOCATIONS = ('azure://stsnowengdev.blob.core.windows.net/landing/');

-- After creating the integration, run:
--   DESC STORAGE INTEGRATION SNOWENGINEER_AZURE_INT;
-- and grant the returned AZURE_CONSENT_URL / AZURE_MULTI_TENANT_APP_NAME
-- access on the storage account (Storage Blob Data Reader role) in Azure.

CREATE FILE FORMAT IF NOT EXISTS SNOWENGINEER.RAW.FF_CSV_STANDARD
  TYPE = 'CSV'
  FIELD_DELIMITER = ','
  SKIP_HEADER = 1
  FIELD_OPTIONALLY_ENCLOSED_BY = '"'
  NULL_IF = ('', 'NULL')
  EMPTY_FIELD_AS_NULL = TRUE;

CREATE STAGE IF NOT EXISTS SNOWENGINEER.RAW.STG_AZURE_LANDING
  STORAGE_INTEGRATION = SNOWENGINEER_AZURE_INT
  URL = 'azure://stsnowengdev.blob.core.windows.net/landing/'
  FILE_FORMAT = SNOWENGINEER.RAW.FF_CSV_STANDARD;

-- Snowpipe: auto-ingest option (used if you go straight Blob -> Snowpipe
-- instead of routing through ADF). Requires an Event Grid subscription
-- pointed at the SQS-equivalent notification integration Snowflake gives you
-- after CREATE PIPE -- see DESC PIPE output for the queue URL to wire up
-- in Azure Event Grid.
CREATE PIPE IF NOT EXISTS SNOWENGINEER.RAW.PIPE_SALES_EXTRACT
  AUTO_INGEST = TRUE
  AS
  COPY INTO SNOWENGINEER.STAGING.SALES_ORDERS_STAGING
  FROM @SNOWENGINEER.RAW.STG_AZURE_LANDING/blobs/
  PATTERN = '.*daily_sales_extract.*[.]csv'
  FILE_FORMAT = (FORMAT_NAME = SNOWENGINEER.RAW.FF_CSV_STANDARD)
  FORCE = FALSE;  -- FALSE = relies on load history so re-uploads of identical
                   -- bytes are skipped; changed content with the same filename
                   -- still loads because the file hash differs.

-- NOTE ON TWO VALID ARCHITECTURES:
--   A) Blob -> Snowpipe auto-ingest directly (pipe above), simplest, no ADF.
--   B) Blob -> ADF Storage Event Trigger -> Copy Activity -> Snowflake
--      staging table -> stored proc merge (see pipeline/adf/*.json).
-- This project uses (B) as the "professional pipeline" because it gives you
-- an orchestration layer with retries, logging, and multi-step control that
-- a bare Snowpipe doesn't -- which is the pattern most JDs for this role
-- actually describe (ADF + Snowflake, not just Snowpipe alone).
