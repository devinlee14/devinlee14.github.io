# SAP S/4HANA Data Migration Simulation

An end-to-end data migration of legacy HR and finance data into SAP S/4HANA, run the way a migration project runs it:
profiling, mapping workbook, cleansing and transformation, validation, two mock loads, reconciliation, issue register and cutover plan.

**Case study:** https://devinlee14.github.io/projects/sap-data-migration/

> **Data note:** the company and all its data are simulated. Legacy data is deliberately messy in realistic ways:
> - duplicates
> - several spellings of the same value
> - Indonesian and English number formats
> - empty mandatory fields
> - renamed departments
>
> The target layout follows the S/4HANA migration templates. A small stand-in for the target system applies the checks the real system applies on import.

## Scenario

- A fictional manufacturing group (company codes ID10 and ID20) goes live on S/4HANA on 1 January 2026.
- Cut-off date: 31 December 2025.

| Seq | Object | Source | Depends on |
|---|---|---|---|
| 1 | Configuration (cost centres, banks, payment terms, reconciliation accounts) | S/4HANA set-up | – |
| 2 | Supplier (business partner: general, tax, bank, company data) | Legacy ERP vendor master | Configuration |
| 3 | AP open items | Legacy AP subledger at 31.12.2025 | Suppliers |
| 4 | Employee master (IT0000/0001/0002/0009/0105/0185, tax) | HR spreadsheets | Configuration |

## Results

| | Mock 1 (rules v1) | Mock 2 (rules v2 + business corrections) |
|---|---|---|
| Records extracted | 8,853 | 9,326 |
| In-scope records migrated | 40.5% | 97.2% |
| Records rejected by the system | 4,786 | 0 |
| Duplicate suppliers merged | 32 | 92 (of 94 planted, 0 wrong merges) |
| Unexplained AP difference vs aging report | IDR 50.4 bn | IDR 0 |
| Supplier names truncated (record-level recon) | 26 | 0 |

**The key finding:** mock 1 balanced on counts but was IDR 50.4 bn short on amounts.
- **Cause:** the v1 parser read only English number formats ("1,250,000.00") and turned anything unreadable into 0.
- **Effect:** zero-value items are excluded by design, so 616 invoices written as "1.250.000,00" or "Rp 1.250.000" silently disappeared.
- **Detection:** only the amount reconciliation against the legacy AP aging report caught it.

**After mock 2:** 27 issues are logged, 19 of them closed.
- The open items are data gaps owned by business data owners: missing NPWP, bank accounts and NIK numbers.
- 187 AP items (IDR 13.4 bn) are held because their supplier is still incomplete.
- Go/no-go recommendation: hold go-live and run a dress rehearsal once those issues close.

## Structure

```
data/
  legacy/                 extract 1: vendors, AP open items, employees, AP aging report (control totals)
  legacy_delta/           records created between extract 1 and 2, aging report at extract 2
  reference/              S/4HANA configuration: banks, cost centres, payment terms, recon accounts
  business_corrections.csv  fixes supplied by data owners after mock 1
  _answer_key/            planted issues, used only to score the rules (never read by the pipeline)
src/
  generate_legacy.py      builds the simulated legacy landscape
  rules.py                value mappings and transformation rules, v1 and v2
  mapping_spec.py         field mappings, rules, validations (content of the mapping workbook)
  target.py               stand-in for the S/4HANA import checks and post-load extract
  pipeline.py             extract -> cleanse/transform -> deduplicate -> validate -> load -> reconcile
  issues.py               issue register from both mocks
  build_docs.py           Excel deliverables
  run_sql.py              runs sql/ in DuckDB
  build_site_data.py      JSON for the case-study page
sql/
  00_staging.sql
  01_profile_suppliers.sql        completeness and conformity to S/4HANA format
  02_profile_value_variants.sql   spellings per value (input for value mapping)
  03_profile_formats.sql          amount and date patterns
  04_duplicate_candidates.sql     suppliers sharing an NPWP
  05_count_reconciliation.sql     every record in exactly one outcome
  06_amount_reconciliation.sql    aging report vs load file vs S/4HANA
  07_record_level_recon.sql       values sent vs values stored
docs/
  mapping_workbook.xlsx  issue_register.xlsx  reconciliation_report.xlsx  cleansing_log_summary.csv
outputs/mock1, outputs/mock2/
  load_files/  preload_errors.csv  load_errors.csv  cleansing_log.csv  key_mapping.csv
  record_fate.csv  recon_counts.csv  recon_ap_amounts.csv  recon_record_level.csv
```

## Run

```bash
pip install pandas numpy duckdb openpyxl
python src/generate_legacy.py
python src/pipeline.py          # mock1 and mock2
python src/issues.py
python src/build_docs.py
python src/run_sql.py
python src/build_site_data.py
```

## Rule traceability

Every transformation rule has an ID, such as R-SUP-06 (NPWP to 16 digits) or A-03 (amount parsing).

The same ID appears in:
- the mapping workbook
- the code
- the cleansing log (one row per changed value)
- the issue register

This means any value in S/4HANA can be traced back to its legacy source and the rule that produced it.
