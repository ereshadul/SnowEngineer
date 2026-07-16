# Architecture Handoff — GlobalTrader Inc. Data Platform

You've just joined GlobalTrader Inc. as their Snowflake Platform Engineer. This
document is the spec the architect handed you on day one. Nobody is going to
explain it further — your job across the ROADMAP is to build it, and to
understand *why* each piece is shaped the way it is well enough to defend it
in a design review.

## 1. The one non-negotiable constraint: cloud mismatch

**The Snowflake account lives on AWS (`us-east-1`). The source system and
ingestion pipeline live on Azure.** This is not a mistake — it's how
GlobalTrader actually got here: Azure was the corporate standard when the ERP
and data factory were stood up two years before Snowflake was chosen, and
Snowflake was picked afterward for its multi-cloud story rather than
re-platforming the ingestion side onto AWS.

This single fact drives several downstream decisions you need to internalize:

- **No Private Link across clouds.** Private connectivity (Azure Private
  Link / AWS PrivateLink) only works when the Snowflake deployment and the
  data source are on the *same* cloud. Since they aren't, the storage
  integration path from Azure Blob to the Snowflake stage travels over the
  public internet, authenticated via an Azure AD app registration (the
  `AZURE_CONSENT_URL` / `AZURE_MULTI_TENANT_APP_NAME` you get back from `DESC
  STORAGE INTEGRATION`) rather than a VPC-private path. That's a real
  security conversation, not a footnote — flagged again in
  `INTERVIEW_PREP.md`.
- **Egress cost is real and one-directional.** Data leaving Azure Blob
  Storage to cross into AWS incurs Azure egress bandwidth charges. Data
  movement *within* Snowflake once it's landed (AWS) is normal Snowflake
  compute/storage billing. Anyone doing cost modeling for this platform has
  to account for both bills, from two different cloud providers, and they
  don't show up in the same invoice.
- **Latency is asymmetric and out of your control.** You can't tune
  cross-cloud network latency the way you can tune a warehouse. Batch
  ingestion (the daily extract pattern this project uses) tolerates this
  fine; if GlobalTrader ever wants sub-minute streaming freshness, that's the
  point where "just use Snowpipe Streaming" stops being a slam dunk and
  becomes an architecture discussion.
- **Disaster recovery is not symmetric.** If AWS us-east-1 has a bad day,
  your Snowflake account is affected regardless of Azure's health, and vice
  versa for the ingestion side. Two independent blast radii, not one.

## 2. Layered data model

```
RAW        -- landing zone, append/merge target, one-to-one with source shape
STAGING    -- transient, truncate-and-reload per pipeline run
CURATED    -- dbt-owned marts, business logic lives here, this is what BI reads
OPS        -- pipeline run logs, monitoring, operational metadata
```

Nothing downstream of RAW trusts upstream shape to stay stable — that's what
the schema-migration and dbt layers exist to insulate against.

## 3. Ingestion (two valid paths, built side by side on purpose)

**Path A — ADF orchestrated (the "professional" path, primary):**
`generate_daily_drop.py` (simulated ERP) → `upload_watcher.py` uploads to Azure
Blob (`landing/daily_sales_extract.csv`, same filename every run) → Azure
`Microsoft.Storage.BlobCreated` event → ADF `BlobEventsTrigger` → Copy
Activity into `STAGING.SALES_ORDERS_STAGING` → `RAW.SP_MERGE_SALES_ORDERS_FROM_STAGING()`
merges into `RAW.SALES_ORDERS` on `order_id` → every run logs to
`OPS.PIPELINE_RUN_LOG`, success or failure.

**Path B — Snowpipe auto-ingest (the comparison path):**
Same blob landing, but Snowflake's `PIPE_SALES_EXTRACT` auto-ingests directly
via Event Grid notification, no orchestration layer, no retry/logging control.

You build both. The interview answer you're working toward is *not* "ADF is
better" or "Snowpipe is better" — it's being able to articulate the tradeoff
(orchestration, retries, multi-step control, cost, operational visibility)
for whichever one a given use case actually needs.

## 4. RBAC model

Functional roles, not one god-role:

| Role | Purpose | Warehouse |
|---|---|---|
| `LOADER_ROLE` | ADF/Snowpipe service identity, RAW+STAGING write | `LOAD_WH` |
| `TRANSFORMER_ROLE` | dbt run identity, RAW read, CURATED write | `TRANSFORM_WH` |
| `ANALYST_ROLE` | BI/reporting, CURATED read-only | `REPORT_WH` |
| `SECURITYADMIN` | owns role/user grants (built-in) | — |
| `SYSADMIN` | owns database/schema/warehouse objects (built-in) | — |

Grants are additive and scoped to the narrowest object that makes the
pipeline work — a role should never have more than the layer it touches. If
you ever write `GRANT ... ON DATABASE ... TO ROLE LOADER_ROLE` where a schema-
or table-level grant would do, that's a finding in a security review, not a
convenience.

## 5. Governance

- **Dynamic data masking** on PII columns (`CONTACTS.EMAIL`, `CONTACTS.PHONE`)
  — unmasked only for roles that need it, masked (or partially masked) for
  everyone else, enforced at query time regardless of which tool issues the
  query.
- **Row access policies** — region-scoped access so an APAC analyst role
  can't see EMEA rows, without needing a separate table per region.
- **Tag-based classification** (`SYSTEM$SENSITIVE` / custom tags) on PII
  columns so masking policy assignment is driven by tag, not by a
  hand-maintained list of column names.

## 6. DR posture

- **Time Travel**: differentiated retention (short for dev, longer for prod)
  — this is a cost/recovery-window tradeoff, not "set it to the max and
  forget it."
- **Fail-safe**: 7 days, not configurable, understand it as the *last resort*
  Snowflake-support-ticket recovery path, not something you design around.
- **Zero-copy clone**: how dev/test environments get realistic data without
  duplicating storage cost — clone `PROD` into `DEV` on demand, understand
  what does and doesn't get cloned (grants, tasks/streams state).

## 7. CI/CD

GitHub Actions: PR opens → `terraform plan` + dbt compile as a check, nothing
applied. Merge to `main` → `terraform apply` (Azure infra + Snowflake account
objects), schema migration tool runs pending DDL changes in order, `dbt run`
+ `dbt test`. Secrets (Snowflake key-pair, Azure service principal) live in
GitHub Actions secrets, never in the repo.

## 8. Monitoring & cost

`ACCOUNT_USAGE.QUERY_HISTORY`, `WAREHOUSE_METERING_HISTORY`, and
`ACCESS_HISTORY` are the primary instruments — cost attribution by warehouse
and by tag, query profiling to find spilling/pruning problems before they
become a warehouse-sizing decision.

## 9. Performance

Clustering keys on `RAW.SALES_ORDERS_BULK` (`order_date, region`), warehouse
sizing as a scan-time lever vs. multi-cluster warehouses as a concurrency
lever (these solve different problems — conflating them is a common
interview mistake), and reading `LOCAL_DISK_IO` / `REMOTE_DISK_IO` bytes
spilled in a query profile as the signal that a warehouse is undersized for
its workload.

## 10. Secure Data Sharing

`RAW.SALES_ORDERS` shared to a consumer account via a Snowflake Share object
— zero data copy, consumer queries live data, GlobalTrader controls exactly
which columns/rows via a secure view in front of the share.

## 11. Stretch layer

Snowpark Python replacing a SQL transformation step, an Apache Iceberg
external table over `SALES_ORDERS_BULK`, Search Optimization Service on a
point-lookup query pattern, Query Acceleration Service on a scan-heavy ad hoc
query. These are "nice to have deeper" topics that showed up in senior/AI
platform-engineer JDs (Apple's listing specifically) — not core to the
pipeline working, but worth being conversational about.

## 12. What happens after this ships (don't read ahead)

Phase 4 of `ROADMAP.md` puts you two years into the future, inheriting this
exact platform after someone else has been running it. Nothing about that
phase is pre-built yet — it gets handed to you as its own drop when you get
there, the same way a real on-call rotation would.
