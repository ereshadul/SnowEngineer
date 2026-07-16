# Roadmap — Zero to Superhero

This is the full task breakdown for the GlobalTrader Inc. build-out described
in `ARCHITECTURE.md`. Five phases, in order. Each task has an ID
(`phase.number`) — use that ID in commit messages via `scripts/git_update.py`
and in GitHub Issue titles via `scripts/create_github_issues.py`, so the two
stay traceable to each other.

Check things off as you go. Don't skip ahead to Phase 4 — it's designed to be
read cold, later.

---

## Phase 0 — Environment & Foundations
*area:setup*

- [ ] **0.1** Confirm the Snowflake trial account: note account locator,
      cloud platform + region (should read AWS / us-east-1), and edition.
- [ ] **0.2** Confirm the Azure subscription is active; decide on the
      resource group naming convention (`rg-snowengineer-<env>`, already
      assumed in `pipeline/terraform/main.tf`).
- [ ] **0.3** Install local tooling: Terraform CLI, Azure CLI (`az login`),
      SnowSQL or `snowflake-cli`, Python 3.10+, `dbt-core` + `dbt-snowflake`.
- [ ] **0.4** Set up auth for both providers: an Azure service principal for
      Terraform, and a Snowflake user with key-pair auth (not password) for
      Terraform/CI. Do not commit either credential.
- [ ] **0.5** Clone the fresh repo locally, run `python scripts/git_update.py
      --init "0.5: repo scaffold"` once to confirm the git workflow works
      end to end (see `scripts/git_update.py` for what `--init` does).

## Phase 1 — Core Platform Implementation
*"the architect handed you this design — build it"*

- [ ] **1.1** Read `ARCHITECTURE.md` fully. Before writing any code, sketch
      the account/RBAC/layer diagram in your own words — forces you to
      actually parse it instead of pattern-matching on the file tree.
- [ ] **1.2** `area:terraform` — Azure landing infra: storage account, blob
      container, Data Factory, Key Vault, Event Grid system topic. Already
      scaffolded in `pipeline/terraform/main.tf` — run `terraform init &&
      terraform plan` and read every line of the plan before `apply`.
- [ ] **1.3** `area:terraform` — Terraform module for the Snowflake account
      itself (not just Azure): warehouses, databases, schemas, resource
      monitors, as code, using the `snowflake-labs/snowflake` provider. This
      is the #1 scope item on real Snowflake Platform Engineer JDs — pipeline
      infra alone isn't the job.
- [ ] **1.4** `area:rbac` — RBAC module: `LOADER_ROLE`, `TRANSFORMER_ROLE`,
      `ANALYST_ROLE`, their warehouse/schema grants, and a resource monitor
      per warehouse. Write it as a named, reusable Terraform module — not
      inline SQL — so it can be reviewed and diffed like any other design
      decision.
- [ ] **1.5** `area:schema-mgmt` — Adopt a schema migration tool (e.g.
      `schemachange`) for RAW/STAGING/CURATED DDL. Convert the existing
      `sql/01`–`04` scripts into versioned, numbered migrations that a CI job
      can apply idempotently.
- [ ] **1.6** `area:pipeline` — Verify the ADF end-to-end flow (Path A) against
      live Azure infra: drop a file, confirm the trigger fires, confirm the
      merge lands correctly, confirm `OPS.PIPELINE_RUN_LOG` gets a row either
      way.
- [ ] **1.7** `area:pipeline` — Finish the Snowpipe auto-ingest path (Path B)
      side by side with Path A. Get both working against the same landing
      container so you can genuinely compare them, not just read about it.
- [ ] **1.8** `area:pipeline` — Streams & Tasks: incremental CDC from RAW into
      a curated layer, instead of a full merge every time.
- [ ] **1.9** `area:dbt` — Scaffold a dbt project on top of RAW/STAGING:
      staging models, one mart, basic tests (`unique`, `not_null` on
      `order_id`).
- [ ] **1.10** `area:ci-cd` — GitHub Actions: PR → `terraform plan` + `dbt
      compile` as a check; merge to `main` → `terraform apply` + schema
      migration + `dbt run`/`dbt test`.
- [ ] **1.11** `area:governance` — Dynamic data masking on
      `CONTACTS.EMAIL`/`PHONE`, a row access policy scoped by region, and
      tag-based classification driving the masking assignment.
- [ ] **1.12** `area:dr` — Time Travel retention per environment, understand
      Fail-safe, zero-copy clone `PROD` → `DEV`.
- [ ] **1.13** `area:monitoring` — Cost/warehouse dashboard queries against
      `ACCOUNT_USAGE`, and a walkthrough of reading a query profile.
- [ ] **1.14** `area:performance` — Clustering key on
      `RAW.SALES_ORDERS_BULK`, a warehouse-sizing experiment (same query,
      three warehouse sizes, compare), and spill diagnostics from a
      deliberately undersized warehouse.
- [ ] **1.15** `area:sharing` — Share `RAW.SALES_ORDERS` with a second
      (consumer) account via a Secure Data Share, fronted by a secure view.
- [ ] **1.16** `area:debugging` — **Fix what you broke.** Somewhere in the
      Terraform, SQL, and pipeline code you've been running since Phase 0
      there are a handful of realistic implementation mistakes — the kind a
      real engineer makes and only finds when something misbehaves in
      testing or review, not when reading the code top to bottom looking for
      bugs. No list is provided here on purpose. Test each piece
      deliberately (run a `terraform plan` twice, re-run the merge on
      overlapping data, review every `GRANT` against the RBAC model in
      §4 of `ARCHITECTURE.md`) and fix what you find. If you get stuck
      finding one, ask — that's a legitimate use of "getting help," it's the
      giving-up-and-not-asking that would hurt you here.
- [ ] **1.17** `area:cross-cloud` — Document (in a short note, your own
      words) how the AWS-Snowflake / Azure-pipeline split shows up
      concretely in what you built: which hop crosses the cloud boundary,
      what auth secures it, and what it costs.

## Phase 2 — Stretch Topics
*stretch-goal*

- [ ] **2.1** Snowpark Python replacing one SQL transformation step.
- [ ] **2.2** Apache Iceberg external table over `SALES_ORDERS_BULK`.
- [ ] **2.3** Search Optimization Service on a point-lookup query pattern —
      measure before/after.
- [ ] **2.4** Query Acceleration Service on a scan-heavy ad hoc query —
      measure before/after.

## Phase 3 — Interview Readiness

- [ ] **3.1** Work through `INTERVIEW_PREP.md` topic by topic. Answer out
      loud or in writing before checking anything — the point is retrieval,
      not recognition.
- [ ] **3.2** Whiteboard exercise: design this platform from a blank page,
      time-boxed to 20 minutes, no notes.
- [ ] **3.3** Mock troubleshooting scenario: talk through how you'd diagnose
      "the daily load didn't run last night" from `OPS.PIPELINE_RUN_LOG`
      backward, out loud, as if explaining it to an interviewer.

## Phase 4 — Brownfield: Two Years Later
*Delivered separately, when you get here — do not read ahead.*

- [ ] **4.1** Inherit the platform as it exists after two years of
      unmanaged growth: cost has crept up. Find and fix it.
- [ ] **4.2** Performance has degraded under real usage patterns. Find and
      fix it.
- [ ] **4.3** Security gaps have accumulated. Find and fix them.

This phase is intentionally not pre-built — the specific "two years of
drift" scenario gets crafted and dropped in right before you're ready for
it, so it's a genuine debugging exercise instead of a solved puzzle you
already have the answer key for.

---

## Labels reference (for GitHub Issues)

`area:setup` `area:terraform` `area:rbac` `area:schema-mgmt` `area:pipeline`
`area:dbt` `area:ci-cd` `area:governance` `area:dr` `area:monitoring`
`area:performance` `area:sharing` `area:cross-cloud` `area:debugging`
`stretch-goal` `phase:interview`
