# SnowEngineer

GlobalTrader Inc. data platform build-out — Azure + Snowflake, targeting the
Senior/AI Snowflake Platform Engineer role profile.

## What's in this drop

```
data/                          Base CSVs, loaded once at bootstrap
  accounts.csv                 30 accounts (incl. Meridian Industrial Group, Vantix Aerospace Systems)
  contacts.csv                 55 contacts across those accounts
  products.csv                 20 products, 5 categories
  sales_orders_historical.csv  400 historical orders (Jan 2025 - Jun 2026)

dropzone/                      Where the "source system" drops files
  (daily_sales_extract.csv lands here — created by generate_daily_drop.py)

pipeline/
  generate_daily_drop.py       Simulates the ERP writing a same-named daily extract
  upload_watcher.py            Watches dropzone, uploads changed file to Azure Blob
  adf/
    pipeline_load_sales_extract.json   ADF pipeline: Copy -> Merge -> Log
    trigger_storage_event.json         BlobCreated event trigger (fires on overwrite too)
    linked_services_and_datasets.json  Blob + Snowflake linked services/datasets
  terraform/
    main.tf                    Storage account, container, Data Factory, Event Grid system topic

sql/
  01_setup_azure_integration_and_stage.sql   Storage integration, stage, file format, Snowpipe
  02_tables.sql                              Staging/target/ops/dimension tables
  03_merge_procedure.sql                     Idempotent MERGE (handles same-file overwrite safely)
  04_bulk_data_generator.sql                 SP to generate 1M-20M+ synthetic rows for tuning practice
```

## How the trigger actually works end to end

1. `generate_daily_drop.py` writes `dropzone/daily_sales_extract.csv` — **same
   filename every run**, new rows each time (this mirrors how a real ERP/legacy
   system extract usually behaves — it doesn't timestamp its own filenames).
2. `upload_watcher.py` polls the dropzone, hashes the file, and on any change
   uploads it to Azure Blob (`landing/daily_sales_extract.csv`), **overwriting**
   the existing blob.
3. Azure emits a `Microsoft.Storage.BlobCreated` event on that overwrite —
   this fires even when the blob name already existed, which is the detail
   that makes the same-filename pattern work at all.
4. ADF's `BlobEventsTrigger` (`trigger_storage_event.json`) is subscribed to
   that event and kicks off `PL_Load_SalesExtract_Blob_To_Snowflake`.
5. The pipeline copies the raw file into `STAGING.SALES_ORDERS_STAGING`
   (truncate + load), then calls `RAW.SP_MERGE_SALES_ORDERS_FROM_STAGING()`,
   which **MERGEs on order_id** into `RAW.SALES_ORDERS` — so retries, partial
   re-drops, or duplicate triggers can't create duplicate rows.
6. Every run — success or failure — writes a row to `OPS.PIPELINE_RUN_LOG`.

An alternative simpler path (`PIPE_SALES_EXTRACT` in
`01_setup_azure_integration_and_stage.sql`) shows the same thing done with
bare Snowpipe auto-ingest instead of ADF, for comparison — worth building
both so you can explain the tradeoff in an interview.

## Setup order

```bash
pip install azure-storage-blob --break-system-packages

# 1. Deploy Azure infra
cd pipeline/terraform && terraform init && terraform apply

# 2. Run Snowflake setup (as ACCOUNTADMIN/SECURITYADMIN)
#    01 -> 02 -> 03 -> 04, in Snowsight or SnowSQL

# 3. Import the ADF pipeline/trigger/datasets JSON into your Data Factory
#    (Author -> ARM template import, or via `az datafactory` CLI)

# 4. Point AZURE_STORAGE_CONNECTION_STRING at your storage account, then:
python3 pipeline/upload_watcher.py &          # start the watcher
python3 pipeline/generate_daily_drop.py       # drop a file, watch it fire
```

## Bulk data for performance work

```sql
CALL RAW.SP_GENERATE_BULK_SALES(10000000);   -- 10M rows, no data transfer needed
ALTER TABLE RAW.SALES_ORDERS_BULK CLUSTER BY (order_date, region);
SELECT SYSTEM$CLUSTERING_INFORMATION('RAW.SALES_ORDERS_BULK', '(order_date, region)');
```

## Job-market check (why this shape)

Pulled current JDs for Senior/Platform-level Snowflake roles (Apple's
*Snowflake Platform Engineer, AI & Data Platforms*, JD Power's *Senior Data
Platform Engineer, Snowflake*, plus several Azure-stack postings) to sanity
check scope. Consistent asks across all of them:

- **IaC + CI/CD ownership** of the Snowflake account itself (not just
  pipelines) — JD Power's listing literally lists this as the #1 scope item.
- **RBAC/governance as a named responsibility**, not a footnote.
- **Snowpipe / Streams & Tasks / managed connectors** for ingestion — matches
  what's built here.
- **Observability & cost monitoring** via ACCOUNT_USAGE and query profiling —
  next module to add.
- A few (Apple) go further into **Snowpark Python, Apache Iceberg external
  tables, Search Optimization Service, and Query Acceleration Service** —
  worth flagging as stretch topics once the core platform module is done.
- **dbt** shows up in nearly every Azure-stack posting as the transformation
  layer sitting on top of Snowflake.

This matches the 5-area platform module from before (Terraform, dbt, CI/CD,
RBAC, monitoring) — nothing in the research suggests changing direction, just
confirms it, plus surfaces Iceberg/Search Optimization/Query Acceleration as
things to fold in once the fundamentals are solid.
