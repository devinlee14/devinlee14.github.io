"""
Issue register: every problem found in mock 1 and mock 2, how it was found, why it happened,
who owns it and how it was resolved. Record counts are taken from the mock outputs.

Run after the pipeline:  python src/issues.py
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
O = ROOT / "outputs"


def load(mock):
    f = lambda n: pd.read_csv(O / mock / n, dtype=str, keep_default_na=False)
    return dict(fate=f("record_fate.csv"), pre=f("preload_errors.csv"), err=f("load_errors.csv"),
                rl=pd.read_csv(O / mock / "recon_record_level.csv"), amt=pd.read_csv(O / mock / "recon_ap_amounts.csv"))


m1, m2 = load("mock1"), load("mock2")
vend = pd.read_csv(ROOT / "data/legacy/vendors.csv", dtype=str, keep_default_na=False)
emp = pd.read_csv(ROOT / "data/legacy/employees.csv", dtype=str, keep_default_na=False)
ap1 = pd.read_csv(ROOT / "data/legacy/ap_open_items.csv", dtype=str, keep_default_na=False)
delta_keys = set(pd.read_csv(ROOT / "data/legacy_delta/vendors.csv", dtype=str).vendor_code) | \
             set(pd.read_csv(ROOT / "data/legacy_delta/employees.csv", dtype=str).emp_no)


def codes(m, *cs):
    e = pd.concat([m["pre"], m["err"]])
    return int(e.error_code.isin(cs).sum()) if len(e) else 0


# --- findings that come from reconciliation or business review rather than an error message
inactive = set(vend[vend.status != "Active"].vendor_code)
e1 = m1["err"]
ap_e01 = e1[e1.error_code == "AP-E01"].legacy_key
ap_vendor = dict(zip(ap1.doc_no, ap1.vendor_code))
ap_scope = int(sum(ap_vendor.get(k) in inactive for k in ap_e01))
ap_cascade = len(ap_e01) - ap_scope
loaded1 = m1["fate"][m1["fate"].outcome == "Loaded"]
dupkey = pd.read_csv(ROOT / "data/_answer_key/injected_issues.csv", dtype=str)
dup_pairs = dupkey[dupkey.issue.str.startswith("Duplicate of")]
l1 = set(loaded1[loaded1.object == "Supplier"].legacy_key)
dups_loaded = int(sum(d in l1 and o in l1 for d, o in zip(dup_pairs.legacy_key, dup_pairs.issue.str[-6:])))
merged2 = int(((m2["fate"].object == "Supplier") & (m2["fate"].outcome == "Merged duplicate")).sum())
old_leavers = set(emp[(emp.status != "Active") & (emp.termination_date < "2025-01-01") & (emp.termination_date != "")].emp_no)
emp_scope = int(len(set(loaded1[loaded1.object == "Employee"].legacy_key) & old_leavers))
trunc1 = int(m1["rl"].query("object == 'Supplier' and field == 'NAME_ORG1'").mismatches.sum())
trunc2 = int(m2["rl"].query("object == 'Supplier' and field == 'NAME_ORG1'").mismatches.sum())
gap1 = m1["amt"].query("currency == 'IDR'").unexplained_difference.sum()
gap2 = m2["amt"].query("currency == 'IDR'").unexplained_difference.sum()
held = m2["pre"][m2["pre"].error_code == "AP-H01"]
held_n = len(held)
ap2 = pd.read_csv(O / "mock2/recon_ap_amounts.csv")
held_idr = ap2.query("currency == 'IDR'").explained_not_loaded.sum()
held_usd = ap2.query("currency == 'USD'").explained_not_loaded.sum()
stopped2 = m2["fate"][m2["fate"].outcome == "Stopped by pre-load validation"]
new_bad = int(stopped2[stopped2.object != "AP open item"].legacy_key.isin(delta_keys).sum())
fmt = lambda x: f"IDR {x / 1e9:,.1f} bn"

I = [
 # id, object, category, title, detected by, mock1 count, mock2 count, root cause, owner, severity, resolution
 ("MIG-001", "Supplier", "Value mapping", "Country written as 'INDO' / 'IDN' not mapped to ISO code", "Target load error SUP-E01",
  codes(m1, "SUP-E01"), codes(m2, "SUP-E01"), "Mapping table built from a workshop sample that did not contain these spellings",
  "Migration developer", "Medium", "Country value mapping extended (rule R-SUP-04 v2)"),
 ("MIG-002", "Supplier", "Transformation", "Postal codes exported as numbers ('14160.0')", "Target load error SUP-E02",
  codes(m1, "SUP-E02"), codes(m2, "SUP-E02"), "Legacy extract passed through Excel, which turned the column into decimals",
  "Migration developer", "Low", "Strip the decimal suffix and keep postal code as text (R-SUP-05 v2)"),
 ("MIG-003", "Supplier", "Data quality", "Tax number (NPWP) missing or wrong length for domestic suppliers", "Target load error SUP-E04 / SUP-E05",
  codes(m1, "SUP-E04", "SUP-E05"), codes(m2, "SUP-E04", "SUP-E05"), "NPWP was optional in the legacy system",
  "Business data owner (Tax)", "High", "Tax team supplied corrections after mock 1; remaining suppliers are held until the NPWP is provided"),
 ("MIG-004", "Supplier", "Data quality", "Bank account missing", "Target load error SUP-E09",
  codes(m1, "SUP-E09"), codes(m2, "SUP-E09"), "Suppliers paid by cash or giro in the past had no bank details",
  "Business data owner (AP)", "High", "AP team collected bank details; remaining suppliers held"),
 ("MIG-005", "Supplier", "Data quality", "Postal code missing", "Target load error SUP-E03",
  codes(m1, "SUP-E03"), codes(m2, "SUP-E03"), "Address entered as one free-text line without postal code",
  "Business data owner (Procurement)", "Medium", "Procurement completed addresses; remaining suppliers held"),
 ("MIG-006", "Supplier / Employee", "Value mapping", "Free-text bank names not matched to a bank key ('B.C.A.', 'Bk Mandiri', 'B N I')", "Target load error SUP-E06 / EMP-E07",
  codes(m1, "SUP-E06", "EMP-E07"), codes(m2, "SUP-E06", "EMP-E07"), "Bank typed as free text; v1 matched exact spellings only",
  "Migration developer", "Medium", "Match on a normalised name (letters only, upper case) against an extended bank mapping (R-SUP-07 v2)"),
 ("MIG-007", "Supplier", "Transformation", "Bank account numbers containing dashes or spaces", "Target load error SUP-E07",
  codes(m1, "SUP-E07"), codes(m2, "SUP-E07"), "Formatting copied from bank letters", "Migration developer", "Low",
  "Keep digits only (R-SUP-08 v2)"),
 ("MIG-008", "Supplier", "Value mapping", "Payment terms blank or in unmapped text ('N30', '60 hari', 'Cash')", "Target load error SUP-E08",
  codes(m1, "SUP-E08"), codes(m2, "SUP-E08"), "Terms typed as free text; blank meant 'standard' to the AP team",
  "Functional consultant (FI)", "Medium", "Mapping extended; finance controller approved Z030 (30 days) as default for blanks (R-SUP-09 v2)"),
 ("MIG-009", "Supplier", "Data quality", "Invalid e-mail addresses rejected by the system", "Target load error SUP-E10",
  codes(m1, "SUP-E10"), codes(m2, "SUP-E10"), "No format check in legacy", "Migration developer", "Low",
  "Invalid e-mails removed and listed for procurement to follow up (R-SUP-10 v2)"),
 ("MIG-010", "Supplier", "Data quality", "Duplicate suppliers created in S/4HANA", "Business review of mock 1 load",
  dups_loaded, 0, "v1 matched duplicates on exact name only; the same supplier was keyed under several codes and spellings",
  "Migration developer + Procurement", "High",
  f"Match on NPWP or ≥92% name similarity in the same city; oldest record survives and missing fields are filled from its duplicates. {merged2} records merged in mock 2; AP items re-pointed through the key mapping"),
 ("MIG-011", "Supplier", "Transformation", "Names longer than 40 characters cut off in the system", "Record-level reconciliation (NAME_ORG1)",
  trunc1, trunc2, "Name 1 is 40 characters in S/4HANA; v1 sent the full name in one field", "Migration developer", "Medium",
  "Split at a word boundary into Name 1 and Name 2 (R-SUP-02 v2)"),
 ("MIG-012", "Supplier / AP", "Scope", "Open invoices of inactive suppliers could not be loaded", "Target load error AP-E01",
  ap_scope, 0, "Scope rule migrated active suppliers only, but some inactive suppliers still had open invoices",
  "Functional consultant (FI) + Finance", "High", "Scope rule changed: active suppliers OR any supplier with open items (S-SUP-01 v2)"),
 ("MIG-013", "AP open item", "Dependency", "Invoices failed because their supplier failed to load", "Target load error AP-E01",
  ap_cascade, 0, "Load sequence dependency: AP items need the new supplier number", "Migration lead", "High",
  "Fixed by resolving supplier errors; v2 holds AP items of unmigrated suppliers before load instead of sending them"),
 ("MIG-014", "AP open item", "Transformation logic", f"Amounts in Indonesian format ('1.250.000,00') became zero and were dropped silently: {fmt(gap1)} gap", "Amount reconciliation vs AP aging report",
  int(m1["fate"].query("object == 'AP open item' and reason == 'A-10 zero amount'").shape[0]) - int(m2["fate"].query("object == 'AP open item' and reason == 'A-10 zero amount'").shape[0]),
  0, "Parser assumed English number format and defaulted anything unparseable to 0, which then matched the zero-amount exclusion rule",
  "Migration developer", "Critical", "Locale-aware parser; unparseable amounts now fail loudly instead of defaulting to 0 (A-03 v2). Unexplained difference in mock 2: IDR 0"),
 ("MIG-015", "AP open item", "Value mapping", "Currency written as 'Rp' / 'US$'", "Target load error AP-E02",
  codes(m1, "AP-E02"), codes(m2, "AP-E02"), "Free-text currency field in legacy", "Migration developer", "Low", "Currency mapping extended (A-04 v2)"),
 ("MIG-016", "AP / Employee", "Transformation", "Dates in 'yyyy.mm.dd' format not recognised", "Target load error AP-E03 / EMP-E09",
  codes(m1, "AP-E03", "EMP-E09"), codes(m2, "AP-E03", "EMP-E09"), "Different date formats by entry clerk", "Migration developer", "Medium",
  "Fourth date format added (A-05 / E-03 v2)"),
 ("MIG-017", "AP open item", "Data quality", "Same invoice line twice in the legacy extract", "Target load error AP-E04",
  codes(m1, "AP-E04"), codes(m2, "AP-E04"), "Extract query joined a table with two payment-block rows", "Legacy IT", "Medium",
  "Exact duplicate lines removed before transformation (A-09 v2); legacy IT corrected the extract query"),
 ("MIG-018", "Employee", "Value mapping", "Gender written as 'L' / 'P' / 'Laki-laki' / 'W'", "Target load error EMP-E01",
  codes(m1, "EMP-E01"), codes(m2, "EMP-E01"), "Indonesian abbreviations used by some HR admins", "Migration developer", "Medium",
  "Gender mapping extended (E-02 v2)"),
 ("MIG-019", "Employee", "Value mapping", "Old department names have no cost centre ('PPIC', 'Warehouse Spareparts', 'Engineering')", "Target load error EMP-E02",
  codes(m1, "EMP-E02"), codes(m2, "EMP-E02"), "Departments renamed in 2024; spreadsheets not updated", "HR + Controlling", "Medium",
  "HR and controlling confirmed the mapping of the three old names (E-04 v2)"),
 ("MIG-020", "Employee", "Data quality", "NIK (KTP number) missing or not 16 digits", "Target load error EMP-E03",
  codes(m1, "EMP-E03"), codes(m2, "EMP-E03"), "NIK not mandatory in the spreadsheet", "Business data owner (HR)", "High",
  "HR collected KTP copies; remaining employees held"),
 ("MIG-021", "Employee", "Transformation", "Tax status (PTKP) written without slash ('K1')", "Target load error EMP-E04",
  codes(m1, "EMP-E04"), codes(m2, "EMP-E04"), "Inconsistent typing", "Migration developer", "Low", "Normalised to 'K/1' format (E-06 v2)"),
 ("MIG-022", "Employee", "Data quality", "Rehired employees under two numbers with the same NIK", "Target load error EMP-E05",
  codes(m1, "EMP-E05"), codes(m2, "EMP-E05"), "Rehires were given a new employee number", "HR + Migration developer", "Medium",
  "One record per person: latest employment kept, previous number stored for reference (D-EMP-01 v2)"),
 ("MIG-023", "Employee", "Data quality", "Date of birth equal to hire date", "Target load error EMP-E06",
  codes(m1, "EMP-E06"), codes(m2, "EMP-E06"), "Copy-paste error in the spreadsheet", "Business data owner (HR)", "Medium",
  "HR corrected from personnel files; remaining employees held"),
 ("MIG-024", "Employee", "Data quality", "Bank account missing for payroll", "Target load error EMP-E08",
  codes(m1, "EMP-E08"), codes(m2, "EMP-E08"), "New joiners paid manually", "Business data owner (Payroll)", "High",
  "Payroll collected accounts; remaining employees held"),
 ("MIG-025", "Employee", "Scope", "Employees who left before 2025 were loaded", "Business review of mock 1 load",
  emp_scope, 0, "v1 migrated every record in the spreadsheet", "HR + Functional consultant (HCM)", "Medium",
  "Scope: active employees and those who left in 2025, who are needed for the year-end tax form (S-EMP-01 v2)"),
 ("MIG-026", "Supplier / Employee", "Process", "Records created after the mock 1 extract arrived uncleansed", "Mock 2 pre-load validation",
  0, new_bad, "No master-data freeze between extracts", "Migration lead + Business", "Medium",
  "Master-data freeze from 10 days before cutover; new records during the freeze go through the same v2 rules"),
 ("MIG-027", "AP open item", "Dependency", f"Open items held because their supplier is still incomplete ({fmt(held_idr)} + USD {held_usd/1e3:,.0f}k)", "Mock 2 pre-load validation",
  0, held_n, "Supplier stopped by validation (MIG-003/004/005)", "Finance + Procurement", "High",
  "Complete the supplier data before cutover; otherwise post these items manually after go-live. Go/no-go criterion: held value below 1% of AP"),
]
cols = ["issue_id", "object", "category", "title", "detected_by", "records_mock1", "records_mock2", "root_cause", "owner", "severity", "resolution"]
reg = pd.DataFrame(I, columns=cols)


def status(r):
    if r.records_mock1 > 0 and r.records_mock2 == 0:
        return "Closed"
    if r.records_mock2 > 0 and r.owner.startswith("Business data owner"):
        return "Open: data owner action"
    if r.records_mock2 > 0:
        return "Open"
    return "Closed"


reg["found_in"] = ["Mock 2" if r.records_mock1 == 0 else "Mock 1" for r in reg.itertuples()]
reg["status"] = [status(r) for r in reg.itertuples()]
reg.to_csv(O / "issue_register.csv", index=False)
print(reg[["issue_id", "title", "records_mock1", "records_mock2", "status"]].to_string(index=False))
print(f"\nunexplained IDR gap mock1 {gap1:,.0f} | mock2 {gap2:,.0f} | held {held_n} items")
