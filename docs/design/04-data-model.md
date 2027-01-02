# Data model

Phase 1 (design), chunk 4. Drafted 21/12/2026. **Revised 21/12/2026 after the [Phase 1 review](../reviews/phase-1-design-review.md)** ([ADR 0005](../decisions/0005-design-corrections-from-phase-1-review.md)). **Revised again 21/12/2026 after the engineering re-review** ([ADR 0006](../decisions/0006-spike-test-pay-control-and-scope.md), [ADR 0007](../decisions/0007-tagged-data-releases.md)): marts by grain, pay control, all-groups scope, release-asset storage, tests T1–T7. Implements the [KPI definitions](03-kpi-definitions.md). Tools are fixed by [ADR 0004](../decisions/0004-tooling-and-semantic-layer.md).

Patterns used: **medallion architecture** (bronze → silver → gold), a **Kimball star schema** in gold, **metric marts** as the semantic layer, **idempotent file-level loads**, **effective-dated mapping tables**, and a **periodic snapshot fact** for forecasts.

## 1. Architecture

```mermaid
flowchart LR
    subgraph Sources [GOV.UK, Open Government Licence v3.0]
        S1[£25k spend files<br/>CSV / XLS / XLSX / ODS]
        S2[OSCAR I extracts<br/>2016-17 – 2021-22<br/>pipe text in zips]
        S3[OSCAR II annual + in-year<br/>XLSX / zips]
        S4[Reference lists<br/>ONS classification guide,<br/>GOV.UK orgs, PESA]
    end
    API[[GOV.UK Search +<br/>Content APIs]] -.discover.-> S1 & S2 & S3
    S1 & S2 & S3 & S4 -->|Python ingest:<br/>download, hash, stream-parse| BRZ[(Bronze<br/>Parquet, text columns,<br/>one table per source era)]
    BRZ -->|dbt staging| SLV[(Silver<br/>typed, unified, status-resolved)]
    SEEDS[/dbt seeds:<br/>release calendar, mappings,<br/>rates, reviews/] --> SLV
    SLV -->|dbt marts| GLD[(Gold<br/>star schema)]
    GLD -->|dbt metric marts| MET[(Gold<br/>metric marts)]
    BRZ & SLV & GLD & MET -->|tagged data release<br/>non-personal tables only| REL[(GitHub Release asset<br/>Parquet, split by era)]
    REL --> EVD[Evidence.dev site<br/>GitHub Pages]
    GLD & MET --> MF[MetricFlow semantic layer<br/>YAML in the dbt project]
```

All of it runs locally: one DuckDB file plus Parquet. No server. Built data is published as a **tagged data release** ([ADR 0007](../decisions/0007-tagged-data-releases.md)): a GitHub Release asset that the site and the written finding pin to.

## 2. Bronze: raw, faithful, replayable, one table per source era

**Rule:** bronze holds what the publisher sent, with lineage, and nothing is interpreted. Every load can be replayed without downloading again.

| Table | Source era | Grain | Notes |
|---|---|---|---|
| `bronze.source_file` | all | One downloaded file (or zip member) | Manifest: `file_id` (sha256), `source_url`, `gov_uk_path`, `source_era`, `zip_member`, `title`, `content_type`, `bytes`, `downloaded_at`, `parse_status`, `parser_version`, and the **return label parsed from the file name** (the forecast XLSX files carry it only there) |
| `bronze.spend_line_raw` | £25k | One row of a £25k file | Canonical columns as text, via the header alias config. Unrecognised columns go into `extra_columns` (JSON) |
| `bronze.spend_reject` | £25k | One unreadable row | `file_id`, `row_number`, `raw_text`, `reason` (K27) |
| `bronze.oscar1_raw` | OSCAR I (to 2021-22) | One row of a pipe-delimited extract | All columns as text. Amounts like `-000000014420995.` kept as text. Holds Plans (incl. `TYPE_BUDEX`), monthly R13 outturn, in-year returns, `BX_VALIDATION_GROUP` |
| `bronze.oscar2_annual_raw` | OSCAR II annual | One row of an annual XLSX | Version `Outturn`, month `P00` only |
| `bronze.oscar2_inyear_raw` | OSCAR II in-year | One row of an in-year zip member (CSV per return, e.g. `MFO-R12-2021-22.csv`) or a forecast XLSX (2025-26) | 91 columns, months `P01`–`P12`, version `Forecast`. No `Period 0` |
| `bronze.oscar_quarterly_raw` | OSCAR II quarterly CSV | One row | The 16-column current-year file, used only to keep the dashboard current between annual releases |
| `bronze.reference_*` | reference | One row per list | ONS public sector classification guide (`reference_pscg_raw`), a GOV.UK organisations snapshot (`reference_govuk_org_raw`), PESA outturn tables |

**Storage and streaming.** OSCAR I zips are 50–115 MB, and each unpacks to about 3 GB of text (about 15 GB across the years). They are **stream-unzipped and parsed straight to Parquet** in chunks and never fully held in memory or on disk as text. Bronze measured 445 MB of Parquet for all ten OSCAR I files (six years, two vintages for four of them). Downloads are listed in the committed `sources/oscar1.csv` (URL, release, year, size, sha256, and `is_selected`, the one vintage per year that dbt reads, [ADR 0010](../decisions/0010-oscar-i-vintage-per-year.md)). Each goes to a temporary path, is checked against the expected size, then renamed into `data/landing/<era>_<fy>_<release>/`, so an interrupted download never looks complete. Bronze files are keyed by hash. The November 2022 zips use Deflate64, so the loader streams them through Info-ZIP `unzip`. Everything under `data/` is gitignored.

**Persistence between builds** ([ADR 0007](../decisions/0007-tagged-data-releases.md), engineering review D1/O4). Every table with no personal data (all OSCAR bronze, silver and gold tables, reference tables and the metric marts) is published as Parquet in a versioned GitHub Release asset, split by era so each file stays under GitHub's 2 GB limit. A rebuild downloads the last release and ingests only new files, so OSCAR I is never re-parsed. Supplier-level and £25k line-level tables (`spend_line_raw`, `stg_spend_line`, `int_spend_line`, `dim_supplier`, `fct_spend_line`) are **never** published; they're rebuilt from source. The dbt views over bronze aren't shipped either; dbt rebuilds them. `uv run python -m uk_yearend_spending.release --tag <tag>` writes the release as one flat folder (GitHub release assets have no folders): `bronze__<table>__<file>.parquet`, `warehouse__<table>.parquet` and a `manifest.csv` with rows, bytes and sha256 per file ([ADR 0017](../decisions/0017-release-packaging-and-kpi-check.md)). `data-2026-11` measured 232 files and 772 MB (largest 183 MB); `data-2026-11-r2`, the stage 2 rebuild of the same OSCAR data, 245 files and 776 MB; `data-2026-11-r3`, with the stage 3 marts, 195 files and 777 MB, after the load manifest (`source_file`, one row per loaded file) went into one file to stay under GitHub's 1,000 assets per release; `data-2026-11-r4`, the same tables with the fixes made since, 195 files and 776 MB. The scan also refuses any file with a supplier or £25k line-level column ([ADR 0032](../decisions/0032-release-column-check-and-asset-limit.md)). A rebuild of the same November release takes an `-rN` suffix ([ADR 0026](../decisions/0026-release-revision-tags.md)). The Actions cache isn't relied on (entries unused for 7 days are evicted).

**Idempotency:** loading a file means replacing every row with that `file_id`.

**Header and schema mapping** happens at ingestion via a tested alias config per era. Bronze keeps the original headers in the manifest.

## 3. Silver: typed, unified, rules applied

| Model | Grain | What happens |
|---|---|---|
| `stg_spend_file` | One £25k file in bronze | Its department, months and GOV.UK page from the discovery manifest |
| `stg_spend_line` | One £25k bronze row | Each file's columns → canonical columns through `spend25k_header_aliases`. Dates read day first or month first, by the file's months and then the file's majority ([ADR 0028](../decisions/0028-spend-lines-in-silver.md)), or by its unambiguous dates when fewer than 95% of them fall in the file's months ([ADR 0038](../decisions/0038-spend-file-review-fixes.md), [ADR 0041](../decisions/0041-spend-lines-counted-twice-and-councils.md)); serials, ISO and month names too; a date more than 31 days after the file's months or two years before them is a typo (null). Amounts in pounds, sign from brackets or a minus; text that isn't a number is null. `spend_month` falls back to the file's month for an undated line in a one-month file |
| `int_spend_line` | One £25k bronze row | `line_status`: line, no amount, total row, internal transfer (DfE paying its own funding agency), or in a later file (the same line in a later file of the department, which keeps it; with no date, the transaction number has to match, [ADR 0041](../decisions/0041-spend-lines-counted-twice-and-councils.md)). No £25k threshold: smaller published lines count too. Blank entity → the file's most common entity. Entity → OSCAR organisation via `map_source_org`, by payment date. Only `line` rows go on to `fct_spend_line` |
| `stg_oscar` | One OSCAR row, **all eras unified** | Canonical columns across OSCAR I, II and quarterly. Amount × 1,000 → £. `fy`, `fiscal_month` (0 = annual/plan, 1–12), `version_kind` (`plan` / `outturn` / `forecast`), `return_no` (from version or file name), `release`, `source_era`. Status upper-cased |
| `int_oscar_status_resolved` | One OSCAR key | **Status rule:** keep CONFIRMED or LOCKED. Take SUBMITTED or DRAFT only where no CONFIRMED or LOCKED row exists for the key, and log it |
| `int_oscar_return_dept` | Dept × FY × return | Flags **in-year returns (R0–R12)** where a department is missing, all-zero or entirely Locked. Downstream metrics for those combinations are **null**. An entirely Locked final return (R13) stays valid ([ADR 0006](../decisions/0006-spike-test-pay-control-and-scope.md)). Also flags **arrears**: R12 March equal to R11 March (RDEL slice, within £0.1m) |
| `int_oscar_return_implausible` | Dept × FY × forecast return × control total | Flags a full-year total more than 10× or under a tenth of both returns it's compared with (previous and next, or the two nearest at either end of the year), with at least £100m among them. A return with no rows for the control total counts as zero. Forecast metrics and K29 for those combinations are **null** ([ADR 0022](../decisions/0022-implausible-forecast-returns.md), [ADR 0037](../decisions/0037-empty-control-totals-and-k29-under-the-implausible-rule.md)) |
| `int_oscar_month_outturn` | Dept × control budget (RDEL / CDEL) × cost type (pay / non-pay) × FY × month | Monthly values from the **final return** (K01), plus the **first-reported** value from R12 per the release calendar (K03b, K06, K29, K31b–K33b, K34), null for arrears department-years. OSCAR I `Period 0` is kept as a separate annual row (K37), never added to March |
| `int_spike_test_department_year` | Variant × dept × FY | Pay and non-pay monthly values, run rates and indices for each spike test variant, with `is_in_gate` and the exclusion reason (COVID, arrears, no first-reported March, null pay index, null non-pay index). Feeds `mart_spike_test` and the data quality page |
| `int_sector_reference` | Reference name × valid_from | The ONS guide's and GOV.UK's names with their recipient sector over dates that don't overlap: a closed body keeps its sector, a reclassified one changes on its date ([ADR 0029](../decisions/0029-recipient-sector.md)) |
| `int_restored_supplier` | One £25k line with a cut name | The full supplier name for lines in files that cut names at 20 characters, from the department's other files, by postcode first ([ADR 0035](../decisions/0035-restoring-cut-supplier-names.md)) |
| `int_supplier_match` | Raw supplier spelling | `supplier_norm` from the tested `normalise_supplier_name` macro (case, punctuation, brackets, supplier numbers, cost codes, legal suffixes) and whether the spelling has a company form or a company's legal form. Postcode-assisted grouping is chunk 6's |
| `int_recipient_sector` | Normalised supplier × valid_from | The K19 cascade: reviewed seed → placeholder → ONS guide or GOV.UK → ONS en-bloc name rule → public-sector prefix → `Supplier type` → company-style name → unclassified. Records `sector_source` |
| `int_spend_line_sector` | One £25k line | The line's sector on its payment date |
| `int_cash_month` | OSCAR group × FY × fiscal month | Matched £25k cash by payment month, less payments to central government and NHS recipients, under the paying organisation's OSCAR group ([ADR 0030](../decisions/0030-cash-vs-accruals.md)). No row for a month with a known gap ([ADR 0034](../decisions/0034-known-gaps-in-the-spend-files.md)) |
| `int_comparable_accruals_month` | OSCAR group × FY × fiscal month | Comparable accruals (`is_comparable_to_25k`) from the final return for the organisations with matched lines that FY, with utilisation of provisions kept apart |

## 4. Gold: star schema

```mermaid
erDiagram
    dim_department ||--o{ dim_organisation : "contains"
    dim_organisation ||--o{ fct_spend_line : "paid by"
    dim_organisation ||--o{ fct_oscar_return : "reported by"
    dim_department ||--o{ fct_budget_annual : "dept"
    dim_date ||--o{ fct_spend_line : "payment date"
    dim_fiscal_period ||--o{ fct_oscar_return : "month"
    dim_fiscal_period ||--o{ dim_date : "rolls up to"
    dim_supplier ||--o{ fct_spend_line : "supplier"
    dim_recipient_sector ||--o{ dim_supplier : "sector"
    dim_expense_category ||--o{ fct_spend_line : "category"
    dim_account ||--o{ fct_oscar_return : "account"
    dim_control_budget ||--o{ fct_oscar_return : "budget"
    dim_control_budget ||--o{ fct_budget_annual : "budget"
    dim_forecast_return ||--o{ fct_oscar_return : "return"
```

### Facts

| Fact | Type | Grain | Measures | Additive? |
|---|---|---|---|---|
| `fct_spend_line` | Transaction | One published £25k line (latest version) | `amount_gbp` | Fully additive |
| `fct_oscar_return` | **Periodic snapshot** (one snapshot per return) | Organisation × account × control budget × FY × month × return | `amount_gbp`, `is_outturn_month` (from the release calendar) | Additive across organisation, account and month. **Never across returns** |
| `fct_budget_annual` | Annual snapshot | Dept × control total × FY × `budget_version` (`plan` / `outturn`) × record type × depreciation ringfence | `amount_gbp`. Record type separates `TYPE_BUDEX` carry-forward brought in and surrendered from other plan changes. `is_depreciation_ringfence` keeps the part of RDEL that K09 leaves out, for the benchmark. Source = OSCAR I extract (a cited plans seed is not built) | Additive across departments. Never add plan + outturn |

### Dimensions

| Dimension | Grain | Key attributes | Change handling |
|---|---|---|---|
| `dim_date` | Day | date, fiscal year, fiscal month, `is_march`, `is_april`, working day | Static |
| `dim_fiscal_period` | FY × month (0–12) | label (`Annual`, `Apr`…`Mar`) | Static. No P13/P14 (V6) |
| `dim_department` | **One row per departmental group** | name, code (`DEPARTMENT_GROUP_CODE`), Budget Exchange group per FY (via seed / `BX_VALIDATION_GROUP`), **`is_named_10`**, **`is_included`**, `exclusion_reason` (devolved, parliamentary) | Type 1. Inclusion from the `included_groups` seed |
| `dim_organisation` | OSCAR organisation | code, name, `department_key`, organisation type (department / agency / ALB / NHS / LA), **`publishes_25k`**, **`in_matched_scope`** | Effective-dated department link (organisations move between departments) |
| `map_source_org` (seed) | Department × £25k entity spelling × page × valid_from | → `organisation_code` (null outside the matched scope), `valid_to`, a note | Effective-dated; a row for one GOV.UK page wins over the department's. Defines the **matched scope** (V2). Executive agencies map to their department's own organisation, trading funds and companies to none ([ADR 0028](../decisions/0028-spend-lines-in-silver.md)) |
| `dim_supplier` | Normalised supplier | display name (most common spelling), latest `recipient_sector`, `sector_source`; `is_individual_suspected` comes in chunk 6 | Type 1; a line's own sector is effective-dated in `int_spend_line_sector` |
| `dim_recipient_sector` | Sector (6) | central government, local government and schools, NHS, other public sector, private and third sector, unclassified | Static |
| `dim_expense_category` + `map_expense_type` + `expense_category_rules` | 18 categories, other and unmapped / dept × normalised type / ordered patterns | category, group | Seeds (ADR 0031). The reviewed types must cover 95% of each department's private-sector value; the rules draft the rest |
| `dim_account` | OSCAR economic category / account | code, name, PESA economic group, ESA group, **`is_non_cash`**, **`is_provision_utilisation`** (ADR 0009), **`is_pay`** (`STAFF COSTS`, all ESA codes; ESA group kept for the excluding-ESA-P2 sensitivity), **`is_income_unclassified`** (DEL rows neither resource nor capital), `is_comparable_to_25k` | Seed of codes, checked across eras |
| `dim_control_budget` | Control budget code × detail × FY | DEL / AME, resource / capital, admin / programme, `is_rdel_excl_depreciation`, `is_cdel` | Effective-dated by FY (definitions changed in 2020, 2022 and 2026) |
| `dim_forecast_return` | FY × return × era | return label, `months_outturn` (Rn → n), `horizon_months`, **`is_r_se`** (last before Supplementary Estimates), **`is_first_march_actual`** (R12), `is_final` | From the **release calendar seed**, validated against the data (V4) |

### Seeds (small CSVs in git, reviewed by hand)
`release_calendar` (return → months of outturn, `r_SE`, first-March-actual return; arrears is derived from the data in `int_oscar_return_dept`), `supplementary_estimates` (plan year → Supplementary Estimates publication date, for K09; ADR 0021), `included_groups` (group code × FY → included, `is_named_10`, exclusion reason; ADR 0006), `pay_accounts_check` (staff costs from annual reports and accounts, 10 departments × 2018-19 and 2023-24, cited; K35), `map_source_org`, `map_expense_type`, `dim_expense_category`, `supplier_sector_review` (each department's top 50 by value over the period and a few exceptions, 434 suppliers with dated rows where the ONS reclassified one, and the evidence; K19 step 1, K26; never released), `budget_exchange_rates` (rates by FY, Budget Exchange group and control total, from the Consolidated Budgeting Guidance; K12), `estimates_limits` (the named 10's published Supplementary Estimates limits, cited; K09's benchmark, ADR 0023), `budget_group_map` (FCO's plans into FCDO), `account_flags` (non-cash, pay, comparable), `spend25k_date_basis` (each named department's £25k date basis, payment, mixed or not stated, with the evidence; K07, K08), `spend25k_known_gaps` (months whose £25k files are incomplete, what is missing and the evidence; K23, K28, ADR 0034), `plans_2022_26` (**optional**, only if a reliable source is found: one cited row per department × year × control total).

Large reference lists (ONS classification guide, GOV.UK organisations, PESA tables) are **downloaded by ingestion**, not committed, because they change monthly.

## 5. Metric marts: the semantic layer

| Mart | Grain | Metrics |
|---|---|---|
| `mart_phasing` | Dept × control budget × **cost type** × FY | `cost_type` = all, pay, non-pay (pay and non-pay on the RDEL slice only). K01 (12 month columns), K02 (mean + median), K03, K03b, K04, K05, K06 (split by cost type), **K31–K33 and K31b–K33b** (pay and non-pay rows), K18, K37, the COVID regime flag, the arrears flag |
| `mart_cash_comparison` | OSCAR group × FY | K07, K08, K28, K30 with their numerators and denominators, `coverage_status` and `is_comparable` (0.5 ≤ K28 ≤ 2.0), date basis, and K28 and K30 with utilisation of provisions added back ([ADR 0030](../decisions/0030-cash-vs-accruals.md)) |
| `mart_budget_outturn` | Dept × control total × FY (plan years) | K09–K13 with the benchmark result (`plan_check`) |
| `mart_budget_benchmark` | Named dept × FY × published measure | K09 against the Supplementary Estimates limits, ±1% or £50m (ADR 0023) |
| `mart_forecast_accuracy` | Dept × control budget × FY × return (R0–R12) | K14, K15 (£100m floor, ADR 0024), K17 at the budget group, null flags |
| `mart_forecast_funnel` | Dept (and all included, named 10) × control budget × horizon | K16 bias, MAPE, n, with the sums |
| `int_wording_rule_department_year` | Named dept × plan year | K17 at `r_SE` vs K12 (above or below the limit) on RDEL, with the first-reported pay and non-pay March and run rate; the K36 wording rule's inputs and the linking scatter's split. Not in `mart_budget_outturn`, because `mart_forecast_accuracy` reads that mart |
| `mart_wording_rule` | Variant (headline, with COVID years) | The K36 wording rule: counts and pooled excess each side of the limit, the gap, the wording (ADR 0025) |
| `mart_revisions` | Dept × FY × control budget × month | K29 |
| `mart_spike_test` | Test variant × department (pooled over gate years), plus one `'all'` row per variant holding the outcome | K34 (placebo rank and the 11 placebo excesses), pass flag, pooled numerators and denominators, **K36** outcome; variants: headline, without DHSC and DfE, without DfT 2019-20, final-return, pay excluding ESA-P2, utilisation of provisions kept in |
| `mart_march_detail` | Dept × category × FY | K20 (index, excess, contribution), K22 (March and April–February). No supplier names (ADR 0031) |
| `mart_march_detail_pooled` | Category × FY | K20 and K22 for the named departments with a complete year together: page 5's "all departments" view. Its own mart, so the K20 MetricFlow metric doesn't count these rows twice |
| `mart_transfers` | Dept × sector × FY × month | Public-sector flows by recipient sector (K19), shown separately from purchases |
| `mart_concentration` | Dept (and "all") × FY | K21: March HHI, the mean of the eleven monthly HHIs, ΔHHI and the pooled HHI, with K25 alongside |
| `mart_data_quality` | Named dept × FY | K23, K25 |
| `mart_supplier_review` | Named dept | K26 over the whole period |
| `mart_reconciliation` | Publication × PESA department × FY × control total | K24 ([ADR 0015](../decisions/0015-reconciliation-rules.md)): a PESA department can cover several OSCAR groups, and MHCLG splits across two |
| `mart_parse_rejects` | Bronze file | K27: rows read, rejected and explained |
| `mart_pay_accounts` | Named dept × seeded FY | K35 ([ADR 0016](../decisions/0016-pay-vs-accounts-check.md)): its own mart, as its years are the seeded ones |

**One mart per grain** (engineering review): every metric lives in the mart whose grain matches its definition, so no mart silently sums or picks a level. Each mart column that computes a metric carries dbt `meta: {kpi: Kxx}`.

### Additive vs non-additive metrics

| Kind | Metrics | Rule for BI tools |
|---|---|---|
| Additive | K01, K04, K09, K10, K11 £, K12, K13 BX and U_pre, K14 (within one return), K17, K22, `amount_gbp` | Sum freely |
| Ratio of additive parts | K03, K03b, K05, K06, K07, K08, K20 index, K11 %, K13 use of limit, K18, K28, K30, K31, K31b, K32, K32b, K35, K37 | Marts store **numerator and denominator**. BI recomputes `DIVIDE(SUM(num), SUM(den))` |
| Not re-aggregable | K15, K16, K20 contribution, K21, K29, K33, K33b (a difference of two ratios: recompute from K31 and K32 parts), K34, K36 | Precomputed at every grain the dashboard needs. Display only |

### Serving
- **Evidence** reads the metric marts from a pinned data release tag, plus a slim detail table. It never reads `fct_spend_line`. Target: site data under about 50 MB.
- **MetricFlow** ([ADR 0014](../decisions/0014-metricflow-semantic-layer.md)) defines semantic models over the gold star schema and the metric marts. Every ratio KPI is a ratio metric of its numerator and denominator, so it follows the additivity rules. Fiscal years are mapped to a 1 April date for its time dimension.
- **Parity** ([ADR 0020](../decisions/0020-metricflow-metrics-and-parity-check.md)): each ratio measure counts only rows where the mart's ratio is defined, each KPI metric over `mart_phasing` filters on one cost type, and each KPI metric over `mart_phasing` or `mart_budget_outturn` counts only included groups ([ADR 0040](../decisions/0040-metricflow-counts-included-groups-only.md)). `uk_yearend_spending.semantic` queries every KPI metric with `mf query` at the mart's grain and pooled by financial year, and compares both with the mart.

## 6. Data volumes (estimates, to measure in build)

| Data | Size | Basis |
|---|---|---|
| £25k files | 1–3 GB raw, 2–5 million lines | Sample file sizes (inferred) |
| OSCAR I extracts (2016-17 – 2021-22) | about 0.5 GB of zips, about 15 GB unpacked text | Measured zip sizes; unpacked size from zip directories (review V11). 2019-20 measured 21/12/2026: 3.19 GB text, 1,920,915 rows, parsed in about 16 s with the standard library |
| OSCAR II annual + in-year | about 1.5 GB of XLSX and zips | Measured file sizes (2025-26 forecast returns 620 MB; in-year zips 75–469 MB). 2021-22 in-year zip measured: 13 CSVs, 1.78 GB unpacked |
| Bronze Parquet | 445 MB for OSCAR I (all ten files) | Measured 22/12/2026 |
| Metric marts | Thousands of rows | Aggregated |

The heaviest step is the one-off stream parse of OSCAR I. Its output persists in the data release ([ADR 0007](../decisions/0007-tagged-data-releases.md)), so neither CI nor a rebuild runs it again.

## 7. Tests by layer

| Layer | Test | Kind |
|---|---|---|
| Ingest (pytest) | Header alias maps for every era. Amount parsers incl. `"£623,189,243.00"`, `-38280`, `-000000014420995.`; date parsers incl. `01-Oct-26` | Unit, table-driven |
| Ingest (pytest) | Return label parsed from forecast file names (`MFO_R09_25-26.xlsx` → R09, 2025-26) | Unit |
| Ingest (pytest) | Loading the same file twice leaves bronze unchanged | Idempotency |
| Ingest (pytest) | **T1:** a file re-published at the same URL with different bytes replaces that file's bronze rows (new sha256), never appends. An interrupted download is never renamed into `data/landing/` | Idempotency |
| Bronze → silver (dbt) | Row conservation per file: rows read = staged + rejected | Data test |
| Silver (dbt) | **Status rule:** no key has more than one status kept. Fallback rows logged | Custom test |
| Silver (dbt) | **Era cross-check:** 2021-22 OSCAR I R13 months = final forecast return months, per group × control budget × month, within ±1% or £50m (ADR 0003 C4) | Custom test |
| Silver (dbt) | **Null rule:** a department missing or entirely Locked in an in-year return produces null K14, never 0; an entirely Locked R13 keeps its values | Unit test |
| Silver (dbt) | **Arrears:** flagged department-years agree with the R11/R12 March equality check and have null first-reported metrics | Unit test |
| Silver (dbt) | Release calendar: each return's `months_outturn` agrees with the data's pattern where it can be checked | Data test, severity `warn` |
| Silver (dbt) | **T2:** every (FY, return) in the OSCAR data has a release calendar row | Data test, severity `error` |
| Silver (dbt) | **T3:** every OSCAR economic category code has an `account_flags` row (pay, non-cash, comparable). No ESA-P51 rows in the controllable RDEL slice (disposal accounts are non-cash, [ADR 0008](../decisions/0008-non-cash-exclusions.md)) | Data test, severity `error` |
| Gold (dbt) | Grain uniqueness. Relationships fact → dimension. Accepted values for sectors and flags | Data test |
| Gold (dbt) | `map_source_org` and `dim_organisation` date ranges don't overlap | Data test |
| Metric marts (dbt) | Hand-calculated expected values for K03, K03b, K11, K13, K15, K18, K21, K31b–K33b on fixtures | dbt `unit_tests` |
| Metric marts (dbt) | **T4:** K36 classification for Bookkeeping, Non-pay-specific and Mixed fixtures, the evaluation order and the insufficient-data case | dbt `unit_tests` |
| Metric marts (dbt) | **T7:** placebo baselines leave out March and month m; K34 counts correctly | dbt `unit_tests` |
| Metric marts (dbt) | K35 pay vs accounts within ±10% (rows with a measured expected difference listed, not failed) | Data test, severity `warn` |
| Metric marts (dbt) | Ratios = numerator ÷ denominator. Null when the denominator ≤ 0 or March ≤ 0 | Custom test |
| Metric marts (dbt) | K24 reconciliation (latest release vs latest published outturn), unexplained breaches only | Data test, severity `warn` |
| Metric marts (dbt) | Cash comparison shown only where 0.5 ≤ K28 ≤ 2.0, the April-of-next-year join and each null rule | Custom test (`assert_cash_comparison_gated`) and dbt `unit_tests` |
| Seeds (dbt) | Top-50 sector review covers 100% (K26) | Data test |
| Lint (CI) | ruff on Python; sqlfluff on every dbt and site SQL file, with rules set to the house style in `.sqlfluff` ([ADR 0019](../decisions/0019-pull-request-ci.md)) | CI step |
| Release (CI) | **T5:** the packaging step fails if any table outside the allowlist of non-personal tables is included (no supplier names, no £25k line-level data). Every bronze table and warehouse relation must be classified in `release/allowlist.csv` (`publish`, `rebuild` for views, `never`), and the written folder is scanned against the manifest before it's renamed into place ([ADR 0017](../decisions/0017-release-packaging-and-kpi-check.md)) | Build test (`tests/test_release.py`) |
| Docs (CI) | **T6:** after `dbt parse`, the K-IDs in model column `meta` match the catalogue in doc 03, both ways; catalogue IDs not built yet are listed in `NOT_YET_BUILT`, which fails while it holds a built ID ([ADR 0017](../decisions/0017-release-packaging-and-kpi-check.md)) | Script check (`uk_yearend_spending.kpi_meta`) |
| Semantic layer (CI) | Every built ratio KPI in the additivity table has a metric; `mf query` equals the mart column at the mart's grain and pooled by FY, on the fixtures and on synthetic values that make every ratio both defined and null ([ADR 0020](../decisions/0020-metricflow-metrics-and-parity-check.md)) | Script check (`uk_yearend_spending.semantic`), run by `tests/test_semantic.py` |
| Evidence (CI) | Site builds and every page's queries run on fixtures; fails rather than skips in CI when Node or `site/node_modules` is missing | Build test (`tests/test_site.py`) |

Every pull request runs these on the fixtures in one GitHub Actions job, `.github/workflows/ci.yml` ([ADR 0019](../decisions/0019-pull-request-ci.md)).

**Test fixtures** (ADR 0004 D6): trimmed real £25k files covering every header, encoding and format variant, a trimmed OSCAR I extract (pipe text, including `TYPE_BUDEX`, Locked and lower/upper-case status rows), a trimmed forecast XLSX pair (to test the null rule and the calendar), a trimmed R11/R12/R13 set with an arrears department and an entirely Locked R13 department, and a trimmed ONS guide and GOV.UK organisations sample for sector matching (`scripts/trim_k19_fixtures.py`).

## 8. Tool decisions

**Decided 21/12/2026. See [ADR 0004](../decisions/0004-tooling-and-semantic-layer.md).** DuckDB + Parquet, dbt-core + dbt-duckdb, Python (uv, httpx, python-calamine for XLS/XLSX/ODS, except the OSCAR II XLSX files, which stream through a standard-library reader: [ADR 0011](../decisions/0011-streaming-xlsx-reader.md)), metric logic in dbt marts, a monthly GitHub Action (**amended by [ADR 0007](../decisions/0007-tagged-data-releases.md)**: tagged data releases built by hand until stage 3), and trimmed real fixtures. OSCAR I pipe text is parsed with Python's streaming `zipfile` + `csv` (standard library) into Parquet via DuckDB, so no new dependency is needed.
