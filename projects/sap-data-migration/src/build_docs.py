"""
Build the project documents in docs/:

  mapping_workbook.xlsx       objects & load sequence, field mappings, value mappings, rules, validations
  issue_register.xlsx         issues from mock 1 and mock 2 with owner, root cause, resolution, status
  reconciliation_report.xlsx  count, amount and record-level reconciliation for both mocks
  cleansing_log_summary.csv   values changed per rule and mock

Run after pipeline.py and issues.py:  python src/build_docs.py
"""
from pathlib import Path
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import rules as R

ROOT = Path(__file__).resolve().parents[1]
O, DOCS = ROOT / "outputs", ROOT / "docs"
DOCS.mkdir(exist_ok=True)

HEAD = PatternFill("solid", fgColor="0E2A3A")
SUB = PatternFill("solid", fgColor="DCEFEA")
WHITE = Font(color="FFFFFF", bold=True)
THIN = Border(bottom=Side(style="thin", color="D0D7DE"))

from mapping_spec import SUPPLIER, AP, EMPLOYEE, RULES, CHECKS, OBJECTS


def value_maps():
    rows = []
    for k, v in R.COUNTRY_V2.items():
        rows.append(("Country", k, v, "v1" if k in R.COUNTRY_V1 else "v2"))
    for k, v in R.BANK_V1.items():
        rows.append(("Bank (exact, v1)", k, v, "v1"))
    for k, v in R.BANK_V2_NORM.items():
        rows.append(("Bank (normalised, v2)", k, v, "v2"))
    for k, v in R.TERMS_V2.items():
        rows.append(("Payment terms", k, v, "v1" if k in {x.upper() for x in R.TERMS_V1} else "v2"))
    rows.append(("Payment terms", "(blank)", R.DEFAULT_TERMS, "v2"))
    for k, v in R.CURRENCY_V2.items():
        rows.append(("Currency", k, v, "v1" if k in R.CURRENCY_V1 else "v2"))
    for k, v in R.GENDER_V2.items():
        rows.append(("Gender", k, v, "v1" if k in R.GENDER_V1 else "v2"))
    for k, v in R.DEPT_V2.items():
        rows.append(("Department -> cost centre", k, v, "v1" if k in R.DEPT_V1 else "v2"))
    for k, v in R.COMPANY.items():
        rows.append(("Company code", k, v, "v1"))
    return rows


def sheet(wb, title, header, rows, widths=None, note=None):
    ws = wb.create_sheet(title)
    r0 = 1
    if note:
        ws.cell(1, 1, note).font = Font(italic=True, color="555555")
        r0 = 3
    for j, h in enumerate(header, 1):
        c = ws.cell(r0, j, h)
        c.fill, c.font = HEAD, WHITE
        c.alignment = Alignment(vertical="center", wrap_text=True)
    for i, row in enumerate(rows, r0 + 1):
        for j, v in enumerate(row, 1):
            c = ws.cell(i, j, v)
            c.alignment = Alignment(vertical="top", wrap_text=True)
            c.border = THIN
    for j, w in enumerate(widths or [18] * len(header), 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = ws.cell(r0 + 1, 1)
    ws.auto_filter.ref = f"A{r0}:{get_column_letter(len(header))}{r0 + len(rows)}"
    return ws


# ------------------------------------------------------------------ mapping workbook
wb = Workbook()
ws = wb.active
ws.title = "Cover"
lines = [("SAP S/4HANA data migration: mapping workbook", True), ("Simulated project. All names and numbers are fictional.", False), ("", False),
         ("Scope", True), ("Objects: supplier (business partner), AP open items, employee master", False),
         ("Source: legacy ERP (finance) and HR spreadsheets of a fictional manufacturing group with company codes ID10 and ID20", False),
         ("Cut-off date 31.12.2025, go-live 01.01.2026", False), ("", False), ("Version history", True),
         ("v1  Rules from mapping workshops, used in mock 1", False), ("v2  Rules after mock 1 findings (see Rules sheet and issue register), used in mock 2 and cutover", False),
         ("", False), ("Sheets", True), ("Objects: load sequence and dependencies", False), ("Supplier / AP / Employee: field mapping, source to S/4HANA target field", False),
         ("Value mapping: legacy values to S/4HANA keys", False), ("Rules: transformation rules v1 vs v2 and the issue that changed them", False),
         ("Validations: checks run before load (v2) and by the system on import", False)]
for i, (t, b) in enumerate(lines, 1):
    ws.cell(i, 1, t).font = Font(bold=b, size=14 if i == 1 else 11)
ws.column_dimensions["A"].width = 110
sheet(wb, "Objects", ["Seq", "Object", "Source", "Target template", "Depends on", "Data owner"], OBJECTS, [6, 30, 34, 46, 34, 20])
fh = ["Target structure", "Target field", "Description", "Required", "Legacy field", "Rule", "Transformation"]
fw = [22, 16, 26, 10, 16, 12, 70]
sheet(wb, "Supplier mapping", fh, SUPPLIER, fw)
sheet(wb, "AP open item mapping", fh, AP, fw)
sheet(wb, "Employee mapping", fh, EMPLOYEE, fw)
sheet(wb, "Value mapping", ["Mapping", "Legacy value", "S/4HANA value", "Added in"], value_maps(), [26, 34, 18, 10])
sheet(wb, "Rules", ["Rule", "Object", "Topic", "v1 (mock 1)", "v2 (mock 2)", "Issue"], RULES, [12, 16, 20, 36, 60, 22])
sheet(wb, "Validations", ["Check", "Object", "Rule"], CHECKS, [12, 16, 60])
wb.save(DOCS / "mapping_workbook.xlsx")

# ------------------------------------------------------------------ issue register
reg = pd.read_csv(O / "issue_register.csv")
cols = ["issue_id", "found_in", "object", "category", "title", "detected_by", "records_mock1", "records_mock2", "root_cause", "owner", "severity", "resolution", "status"]
wb = Workbook()
wb.remove(wb.active)
ws = sheet(wb, "Issue register", [c.replace("_", " ").capitalize() for c in cols], reg[cols].values.tolist(),
           [10, 9, 16, 16, 46, 26, 10, 10, 44, 24, 10, 60, 18], note="Simulated project. Records = records affected in each mock.")
sev = {"Critical": "F4C7C3", "High": "FCE8B2", "Medium": "E8F0FE", "Low": "EEEEEE"}
for i in range(len(reg)):
    ws.cell(4 + i, 11).fill = PatternFill("solid", fgColor=sev.get(reg.severity.iloc[i], "FFFFFF"))
    ws.cell(4 + i, 13).fill = PatternFill("solid", fgColor="D9EAD3" if reg.status.iloc[i] == "Closed" else "FCE8B2")
wb.save(DOCS / "issue_register.xlsx")

# ------------------------------------------------------------------ reconciliation report
wb = Workbook()
wb.remove(wb.active)
for m in ["mock1", "mock2"]:
    cnt = pd.read_csv(O / m / "recon_counts.csv").fillna(0)
    sheet(wb, f"{m} counts", list(cnt.columns), cnt.values.tolist(), [16] + [14] * (len(cnt.columns) - 1))
    amt = pd.read_csv(O / m / "recon_ap_amounts.csv")
    sheet(wb, f"{m} AP amounts", list(amt.columns), amt.values.tolist(), [14, 10, 22, 22, 22, 22])
    rl = pd.read_csv(O / m / "recon_record_level.csv")
    sheet(wb, f"{m} record level", list(rl.columns), rl.values.tolist(), [16, 16, 12, 12])
wb.save(DOCS / "reconciliation_report.xlsx")

# ------------------------------------------------------------------ cleansing log summary
parts = []
for m in ["mock1", "mock2"]:
    lg = pd.read_csv(O / m / "cleansing_log.csv", dtype=str)
    parts.append(lg.groupby(["object", "rule"]).size().rename(m))
summary = pd.concat(parts, axis=1).fillna(0).astype(int).reset_index()
summary.to_csv(DOCS / "cleansing_log_summary.csv", index=False)
print(summary.to_string(index=False))
print("docs written:", [p.name for p in DOCS.iterdir()])
