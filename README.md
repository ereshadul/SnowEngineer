# SnowEngineer

GlobalTrader Inc. data platform build-out — Azure-hosted ingestion feeding an
AWS-hosted Snowflake account — built as a zero-to-superhero learning project
for the Senior/AI Snowflake Platform Engineer role profile.

**Start here, in order:**

1. **`ARCHITECTURE.md`** — the design spec, as if handed to you by the
   architect on day one. Read this before touching any code.
2. **`ROADMAP.md`** — the full task breakdown, phase by phase, from
   prerequisites through a final brownfield debugging phase. This is the
   thing you actually work through.
3. **`INTERVIEW_PREP.md`** — Q&A across every area in the roadmap, for
   retrieval practice once you've built the thing you're being quizzed on.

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
    main.tf                    Azure infra: storage account, ADF, Key Vault, Event Grid

sql/
  01_setup_azure_integration_and_stage.sql   Storage integration, stage, file format, Snowpipe, RBAC bootstrap
  02_tables.sql                              Staging/target/ops/dimension tables
  03_merge_procedure.sql                     Idempotent MERGE (handles same-file overwrite safely)
  04_bulk_data_generator.sql                 SP to generate 1M-20M+ synthetic rows for tuning practice

scripts/
  git_update.py                 Task-aware git helper — run this yourself, on your own machine
  create_github_issues.py       Mirrors ROADMAP.md tasks into GitHub Issues via the REST API
```

## Setup order

```bash
pip install azure-storage-blob --break-system-packages

# 1. Deploy Azure infra
cd pipeline/terraform && terraform init && terraform plan   # read the plan before apply
terraform apply

# 2. Run Snowflake setup (as ACCOUNTADMIN/SECURITYADMIN)
#    01 -> 02 -> 03 -> 04, in Snowsight or SnowSQL

# 3. Import the ADF pipeline/trigger/datasets JSON into your Data Factory
#    (Author -> ARM template import, or via `az datafactory` CLI)

# 4. Point AZURE_STORAGE_CONNECTION_STRING at your storage account, then:
python3 pipeline/upload_watcher.py &          # start the watcher
python3 pipeline/generate_daily_drop.py       # drop a file, watch it fire
```

Don't just run this — the whole point of Phase 1 in `ROADMAP.md` is testing
each hop deliberately rather than assuming it works, because some of it
won't on the first try.

## Bulk data for performance work

```sql
CALL RAW.SP_GENERATE_BULK_SALES(10000000);   -- 10M rows, no data transfer needed
ALTER TABLE RAW.SALES_ORDERS_BULK CLUSTER BY (order_date, region);
SELECT SYSTEM$CLUSTERING_INFORMATION('RAW.SALES_ORDERS_BULK', '(order_date, region)');
```

## Using the git scripts

```bash
# One-time, on your own machine (has your GitHub credentials, this sandbox doesn't):
python scripts/git_update.py --init "0.5: repo scaffold"

# After finishing any roadmap task:
python scripts/git_update.py "1.3: Snowflake account Terraform module"

# Mirror the roadmap into GitHub Issues (needs GITHUB_TOKEN env var):
python scripts/create_github_issues.py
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
- **Observability & cost monitoring** via ACCOUNT_USAGE and query profiling.
- A few (Apple) go further into **Snowpark Python, Apache Iceberg external
  tables, Search Optimization Service, and Query Acceleration Service** —
  flagged as stretch topics in `ROADMAP.md` Phase 2.
- **dbt** shows up in nearly every Azure-stack posting as the transformation
  layer sitting on top of Snowflake.

Full breakdown of every area, phase by phase, lives in `ROADMAP.md`.
