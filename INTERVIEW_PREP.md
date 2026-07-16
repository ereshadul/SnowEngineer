# Interview Prep

Organized by the same areas as `ROADMAP.md`. Answer each one cold before
reading further — write your own answer, then compare. The point is
retrieval practice, not recognition.

---

## Terraform & Snowflake account management

**Q: Why manage the Snowflake account itself with Terraform, not just the
Azure pipeline infra?**
A: Because "the pipeline" and "the platform" are different scopes. If only
the Azure side is IaC, then warehouses, roles, and grants live as
tribal-knowledge SQL someone ran once — no diff, no review, no rollback, no
record of who changed a grant and why. Managing the account with Terraform
means every RBAC change, every new warehouse, every resource monitor goes
through the same PR review as application code. This is consistently listed
as the #1 scope item in senior Snowflake platform-engineer JDs.

**Q: What's the practical difference between `terraform plan` catching a
problem and finding out at `apply` time?**
A: `plan` is a dry run against current state — it tells you what *would*
change before anything is touched. Skipping it (or not reading it) means
you find out about a destructive change — like a forced replacement that
drops and recreates a resource — only after it's already happened.

**Q: The Key Vault resource has both a deployer access policy and an ADF
access policy. Why two, with different permission sets?**
A: Least privilege by identity. The deployer (you / CI) needs full secret
lifecycle management (`Get`, `Set`, `List`, `Delete`, `Purge`) to provision
and rotate secrets. ADF's managed identity only ever needs to *read* a
secret at runtime — giving it `Set`/`Delete` would be privilege it never
uses and a bigger blast radius if that identity were ever compromised.

## RBAC

**Q: Why functional roles instead of one broad `DATA_ENGINEER` role?**
A: Functional roles map to what an identity actually *does*
(`LOADER_ROLE` loads, `TRANSFORMER_ROLE` transforms, `ANALYST_ROLE` reads
curated data) rather than who a person *is*. That makes access reviewable —
you can look at a role and know exactly what it's for — and it means
revoking access for one function doesn't require touching a role that also
grants something else.

**Q: What's wrong with `GRANT ALL PRIVILEGES ON DATABASE X TO ROLE Y`?**
A: It grants everything on every current and often future object in that
database to a role that likely only needs a fraction of it — usually
`USAGE` on a schema and `SELECT`/`INSERT` on specific tables. It also makes
the grant impossible to reason about later: nobody can tell from `SHOW
GRANTS` what the role is actually *for*. Least-privilege grants should read
like documentation of the role's job.

**Q: How do Snowflake's built-in roles (`SYSADMIN`, `SECURITYADMIN`,
`ACCOUNTADMIN`) relate to the custom functional roles you create?**
A: `SECURITYADMIN` manages roles and grants; `SYSADMIN` owns and manages
database objects (and is where custom functional roles get created under,
by convention); `ACCOUNTADMIN` is the top of the tree and should rarely be
used for day-to-day work. Custom functional roles get granted to
`SYSADMIN` (or a role hierarchy under it) so admins retain visibility, and
also granted directly to the service/human identities that need them.

## Schema change management

**Q: Why version DDL instead of just running `CREATE TABLE IF NOT EXISTS`
scripts by hand?**
A: `IF NOT EXISTS` only helps you create something once — it does nothing
for *changing* a table that already has data in it (adding a column,
changing a type, adding a constraint). Versioned migrations give you an
ordered, replayable history of every schema change, applied by CI instead
of by hand, so environments can't silently drift from each other.

**Q: What's a rollback strategy for a bad migration that already ran in
production?**
A: Ideally, a forward-fix migration that undoes the change (safer, because
`ALTER` operations on Snowflake are rarely instantly reversible once data
has been written under the new shape) rather than an actual rollback. For
additive changes (new column, new table) this is straightforward; for
destructive changes (dropped column, changed type) you need to have thought
about backward compatibility *before* the migration ran — which is the real
argument for review, not just tooling.

## Pipeline design (ADF vs. Snowpipe)

**Q: When would you choose Snowpipe auto-ingest over an ADF-orchestrated
pipeline, and vice versa?**
A: Snowpipe when you want the simplest possible path from a landing zone to
a raw table, without needing retries, multi-step transformation, or
external logging — it's serverless and cheap for straightforward
COPY-shaped loads. ADF (or another orchestrator) when you need retry logic,
a multi-step flow (copy → merge → log, as this project does), cross-system
orchestration beyond just Snowflake, or a UI/monitoring surface
non-engineers can look at. Most production platforms end up with both:
Snowpipe for simple feeds, orchestration for anything with real business
logic around it.

**Q: This pipeline lands a same-named file every day and relies on a MERGE
to stay idempotent. Why not just timestamp the filename?**
A: Because the source system (a legacy ERP-style extract, in this case)
doesn't timestamp its own output — that's a constraint you inherit, not one
you get to redesign away. The MERGE-on-`order_id` pattern makes the pipeline
correct *regardless* of that constraint: retries, duplicate trigger fires,
or partial re-drops all converge to the same end state instead of creating
duplicate rows.

**Q: What does `FORCE = FALSE` do on the Snowpipe definition here, and why
does it matter for this same-filename pattern?**
A: With `FORCE = FALSE`, Snowpipe uses its load history and skips a file if
it's seen the exact same bytes before — but a changed file with the *same
name* still loads, because the content hash differs. `FORCE = TRUE` would
reload every file every time regardless of whether it changed, which is
wasteful and, for this pattern, unnecessary.

## Streams & Tasks

**Q: What problem do Streams & Tasks solve that a full MERGE every run
doesn't?**
A: A full MERGE re-scans (or at least re-joins against) the entire target
each run, which gets more expensive as tables grow. A Stream tracks exactly
which rows changed since it was last consumed (insert/update/delete), so a
downstream Task only processes the delta — CDC instead of a full
reconciliation every time.

**Q: What happens to a Stream's offset if you don't consume it for a
while?**
A: It keeps accumulating change records against the source table's
retention period — if the stream goes stale beyond that window (tied to the
table's Time Travel retention), it becomes unusable and has to be recreated,
losing the pending changes. This is why Streams need a task actually
scheduled to consume them, not just created and forgotten.

## dbt

**Q: Why put a transformation layer on top of RAW/STAGING instead of doing
business logic in the ADF pipeline or the merge procedure?**
A: The merge procedure's job is landing data correctly (idempotent,
auditable) — not encoding business logic like "how do we define an active
account." Mixing the two makes both harder to change independently. dbt
gives transformations version control, tests, documentation, and lineage
that a stored procedure buried in a pipeline doesn't.

**Q: What's the difference between a dbt test and a schema migration test?**
A: A schema migration is about structure — does the table have the right
columns/types. A dbt test is about data — is `order_id` actually unique, is
`account_id` never null, does a relationship actually hold between two
tables. You need both; neither substitutes for the other.

## CI/CD

**Q: Why should `terraform plan` run on every PR but `apply` only run on
merge to `main`?**
A: `plan` on a PR is a preview — reviewers see exactly what would change
before it's approved, with zero risk since nothing is applied. `apply` on
merge means the only path to actually touching infrastructure is through a
reviewed, merged change — no one applies from their laptop against
production state.

**Q: Where do Terraform's and dbt's secrets live in this CI/CD setup, and
why not in the repo?**
A: In GitHub Actions secrets (or an equivalent secrets manager), injected as
environment variables at runtime. A credential committed to git — even in a
private repo — is effectively permanent (it's in history forever unless you
rewrite it) and visible to anyone with repo read access, which is a much
larger blast radius than "whoever can read the CI secrets store."

## Governance

**Q: How does dynamic data masking differ from just not granting `SELECT`
on a PII column?**
A: You often can't avoid granting `SELECT` on the table at all — the column
just needs to be *unreadable in its raw form* for most roles while staying
usable in aggregate or for a small privileged set of roles. Masking policies
let one table serve both audiences: an analyst role sees `j***@***.com`,
a privileged role sees the real value, same query, same table, no separate
copy of the data.

**Q: What's a row access policy solving that a masking policy doesn't?**
A: Masking hides column *values*; a row access policy hides entire *rows*
from a query's result set based on the querying role/context — e.g., an
APAC-scoped role never sees EMEA rows at all, rather than seeing them with
some field blanked out.

**Q: Why tag-based classification instead of a manually maintained list of
"these are the PII columns"?**
A: A hand-maintained list drifts the moment someone adds a new column and
forgets to update it. Tagging the column at creation time (or via an
automated classification pass) and driving masking-policy assignment off
the tag means the policy stays attached to *any* column carrying that
classification, including ones added later.

## DR (Time Travel, Fail-safe, cloning)

**Q: Why would dev and prod have different Time Travel retention periods?**
A: It's a cost/recovery-window tradeoff. Prod often needs a longer window
to recover from a bad load or accidental delete days later; dev data is
disposable and regenerable, so paying storage cost for a long retention
window there is usually wasted spend.

**Q: Can you restore data from Fail-safe yourself?**
A: No — Fail-safe (the 7-day window after Time Travel expires) is
Snowflake-support-mediated recovery only, not something you can query or
restore from directly. It's a last resort, not a tool you design a recovery
process around.

**Q: What does a zero-copy clone actually copy?**
A: Metadata pointers to the existing micro-partitions, not the underlying
data — so cloning a multi-terabyte table is close to instantaneous and
initially free of extra storage cost. Storage cost only starts accruing on
the clone as it diverges from the source (new/changed micro-partitions).
Grants and some object-level settings do *not* automatically carry over the
same way data does — worth verifying per object type before assuming a
clone is a perfect copy.

## Monitoring & cost

**Q: Where do you look first to answer "why did our Snowflake bill spike
this month"?**
A: `ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY` broken out by warehouse (and
by tag, if warehouses are tagged by team/purpose), cross-referenced against
`QUERY_HISTORY` for the warehouse in question to find what changed —
new heavy queries, a warehouse left without auto-suspend, or a size bump
that didn't get reverted.

**Q: What's the risk of a warehouse without `AUTO_SUSPEND` set aggressively
enough?**
A: It keeps burning compute credits while idle between queries. This is one
of the most common avoidable-cost findings in a real cost review — usually
not malicious, just a default nobody revisited.

## Performance

**Q: A query is slow. How do you tell whether it's a warehouse-sizing
problem or a clustering/pruning problem?**
A: Check the query profile: if it shows heavy bytes scanned relative to
bytes that should have been necessary (poor partition pruning), that's a
clustering problem — scaling the warehouse up won't fix data layout. If
scanning looks efficient but the query shows local/remote spilling (the
warehouse ran out of memory and spilled to disk/remote storage), that's a
sizing problem — clustering won't fix insufficient compute.

**Q: What's the difference between scaling a warehouse up (larger size) and
scaling out (multi-cluster)?**
A: Size addresses how fast a *single* query runs (more compute per query).
Multi-cluster addresses *concurrency* — many queries queuing at once — by
spinning up additional clusters of the same size to serve more queries in
parallel. Throwing size at a concurrency problem (or multi-cluster at a
single-query performance problem) doesn't fix the actual bottleneck.

## Secure Data Sharing

**Q: Why share via a Snowflake Share object instead of exporting data to
the consumer?**
A: Zero data copy — the consumer queries live data directly, so there's no
export/reload cycle, no staleness, and no duplicated storage cost. Access
can be revoked instantly by removing the share, which isn't true once a
file has already been exported somewhere.

**Q: Why front the shared table with a secure view instead of sharing the
raw table directly?**
A: A secure view lets you control exactly which columns/rows the consumer
sees (excluding internal-only columns, applying the same row-level logic
you'd apply internally) without giving the consumer account visibility into
the view's own definition or the underlying table structure.

## Stretch topics (good to be conversational about, not necessarily deep)

**Q: When would you reach for Snowpark Python instead of SQL for a
transformation?**
A: When the logic is genuinely easier to express procedurally (complex
branching, external library calls, ML feature engineering) than as a SQL
statement — not as a default choice. If it's expressible cleanly in SQL,
SQL is usually still the simpler, more reviewable choice.

**Q: What does an Iceberg external table buy you that a native Snowflake
table doesn't?**
A: Data stays in open format (Parquet + Iceberg metadata) in your own
object storage, queryable by other engines (Spark, etc.) without a
Snowflake-proprietary copy — useful when multiple compute engines need to
share the same physical data.

**Q: Search Optimization Service vs. clustering — when does each help?**
A: Clustering helps range-predicate/scan-shaped queries by improving
pruning on a sort order. Search Optimization Service is aimed at
point-lookup/selective-equality/substring searches on high-cardinality
columns that clustering alone doesn't serve well.

**Q: What does Query Acceleration Service actually accelerate?**
A: It offloads parts of eligible large, scan-heavy queries to serverless
compute outside the warehouse, reducing the load on (and cost pressure to
oversize) the warehouse itself for occasional heavy ad hoc queries.

## Cross-cloud (AWS-hosted Snowflake, Azure-hosted pipeline)

**Q: What actually changes in this architecture because the Snowflake
account is on AWS while the pipeline is on Azure?**
A: The Azure→Snowflake data path can't use cloud-private networking
(Private Link only works within one cloud), so it goes over the public
internet via Azure AD-authenticated storage integration instead. Egress
bandwidth is billed by Azure on the way out; Snowflake bills separately on
AWS once data has landed. And DR posture for the two sides is
independent — an AWS incident and an Azure incident are unrelated failure
modes.

**Q: If GlobalTrader wanted sub-minute-latency streaming instead of daily
batch, would this architecture still work as-is?**
A: Not without re-examining the cross-cloud hop specifically — batch
ingestion easily tolerates the added cross-cloud network latency and lack
of private connectivity; a low-latency streaming requirement would make
that same latency and public-internet path a much bigger design
consideration, potentially pushing toward re-evaluating where either the
source system or the Snowflake account itself should live.
