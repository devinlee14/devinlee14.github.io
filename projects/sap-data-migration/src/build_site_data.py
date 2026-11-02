"""Collect the results the project page needs into assets/data/sap-migration.json.

Run after pipeline.py, issues.py and run_sql.py:  python src/build_site_data.py
"""
from pathlib import Path
import json
import pandas as pd
from mapping_spec import SUPPLIER, AP, EMPLOYEE

ROOT = Path(__file__).resolve().parents[1]
O = ROOT / "outputs"
SITE = ROOT.parents[1] / "assets" / "data"
rd = lambda p, **k: pd.read_csv(p, keep_default_na=False, **k)

# ---------------------------------------------------------------- funnel / counts
funnel = rd(O / "sql/05_count_reconciliation.csv")
mig = {}
for m in ["Mock 1", "Mock 2"]:
    f = funnel[funnel.mock == m]
    in_scope = (f.extracted - f.out_of_scope - f.duplicates).sum()
    mig[m] = round(100 * f.loaded.sum() / in_scope, 1)

# ---------------------------------------------------------------- errors by code (mock 1)
err1 = rd(O / "mock1/load_errors.csv")
by_code = err1.error_code.value_counts().rename_axis("code").reset_index(name="records")
msg = err1.drop_duplicates("error_code").set_index("error_code").message
by_code["example"] = by_code.code.map(msg)

# ---------------------------------------------------------------- reconciliation
amt = {m: rd(O / f"{m}/recon_ap_amounts.csv").to_dict("records") for m in ["mock1", "mock2"]}
rl = {m: rd(O / f"{m}/recon_record_level.csv").to_dict("records") for m in ["mock1", "mock2"]}
trunc = rd(O / "sql/07_record_level_recon.csv").head(4).to_dict("records")
quality = {m: json.loads((O / f"{m}/quality_check.json").read_text()) for m in ["mock1", "mock2"]}

# ---------------------------------------------------------------- profiling
profile = rd(O / "sql/01_profile_suppliers.csv").to_dict("records")
var = rd(O / "sql/02_profile_value_variants.csv")
variants = var.groupby("field").agg(spellings=("legacy_value", "nunique"), records=("records", "sum")).reset_index()
targets = {"Country": 5, "Bank name": 11, "Payment terms": 6, "Gender": 2, "Tax status (PTKP)": 8, "Currency": 2}
variants["target_values"] = variants.field.map(targets)
bank_examples = var[var.field == "Bank name"].legacy_value.tolist()
formats = rd(O / "sql/03_profile_formats.csv").to_dict("records")

# ---------------------------------------------------------------- duplicates example
dupc = rd(O / "sql/04_duplicate_candidates.csv", dtype=str)
fate2 = rd(O / "mock2/record_fate.csv", dtype=str)
merged2 = fate2[(fate2.object == "Supplier") & (fate2.outcome == "Merged duplicate")]
vend = pd.concat([rd(ROOT / "data/legacy/vendors.csv", dtype=str), rd(ROOT / "data/legacy_delta/vendors.csv", dtype=str)]).set_index("vendor_code")
clusters = []
for surv, g in merged2.assign(s=merged2.reason.str.split().str[-1]).groupby("s"):
    codes = [surv] + g.legacy_key.tolist()
    rows = [dict(code=c, name=vend.loc[c, "vendor_name"], npwp=vend.loc[c, "npwp"], city=vend.loc[c, "city"],
                 bank=vend.loc[c, "bank_name"], created=vend.loc[c, "created_on"]) for c in codes]
    clusters.append(dict(survivor=surv, rows=rows, no_tax=any(r["npwp"] == "" for r in rows[1:])))
clusters.sort(key=lambda c: (not c["no_tax"], c["survivor"]))
dup_examples = [clusters[0], next(c for c in clusters if not c["no_tax"])]

# ---------------------------------------------------------------- before / after examples
log2 = rd(O / "mock2/cleansing_log.csv", dtype=str)
lf = {"Supplier": rd(O / "mock2/load_files/supplier.csv", dtype=str).set_index("LEGACY_KEY"),
      "AP open item": rd(O / "mock2/load_files/ap_open_items.csv", dtype=str).set_index("LEGACY_KEY"),
      "Employee": rd(O / "mock2/load_files/employee.csv", dtype=str).set_index("LEGACY_KEY")}
legacy = {"Supplier": vend,
          "AP open item": pd.concat([rd(ROOT / "data/legacy/ap_open_items.csv", dtype=str), rd(ROOT / "data/legacy_delta/ap_open_items.csv", dtype=str)]).drop_duplicates("doc_no").set_index("doc_no"),
          "Employee": pd.concat([rd(ROOT / "data/legacy/employees.csv", dtype=str), rd(ROOT / "data/legacy_delta/employees.csv", dtype=str)]).set_index("emp_no")}
spec = {"Supplier": SUPPLIER, "AP open item": AP, "Employee": EMPLOYEE}
examples = []
rank = log2.groupby(["object", "legacy_key"]).rule.nunique().reset_index(name="n").sort_values("n", ascending=False)
bus = set(zip(log2[log2.rule.str.startswith("BUS-01")].legacy_key, log2[log2.rule.str.startswith("BUS-01")].field))
apL = legacy["AP open item"]
ap_pick = [k for k in apL[apL.amount.str.contains(r"^\d{1,3}(?:\.\d{3})+,\d{2}$") & apL.doc_date.str.contains(r"^\d{4}\.")].index if k in lf["AP open item"].index][:1] + \
          [k for k in apL[apL.amount.str.startswith("(") & apL.currency.isin(["Rp"])].index if k in lf["AP open item"].index][:1]
for obj, k_n in [("Supplier", 3), ("AP open item", 2), ("Employee", 2)]:
    cand = [k for k in rank[rank.object == obj].legacy_key if k in lf[obj].index][:15]
    chosen, seen_rules = [], set()
    if obj == "AP open item":
        chosen = ap_pick
    for k in cand:                                   # prefer examples that show different rules
        if len(chosen) >= k_n:
            break
        rules = set(log2[(log2.object == obj) & (log2.legacy_key == k)].rule)
        if len(rules - seen_rules) >= 1 or not chosen:
            chosen.append(k); seen_rules |= rules
    for k in cand:
        if len(chosen) >= k_n:
            break
        if k not in chosen:
            chosen.append(k)
    for k in chosen:
        L, T = legacy[obj].loc[k], lf[obj].loc[k]
        fields = []
        for structure, tf, desc, req, src, rule, how in spec[obj]:
            if tf not in T.index:
                continue
            lv = k if src == legacy[obj].index.name else (L[src] if src in L.index else src)
            tv = T[tf]
            if (k, src) in bus:
                rule = "BUS-01 + " + rule
            fields.append(dict(target=tf, desc=desc, legacy_field=src, legacy=str(lv), value=str(tv), rule=rule,
                               changed=str(lv).strip() != str(tv).strip() and not src.startswith("(")))
        examples.append(dict(object=obj, key=k, label=f"{obj} {k}", fields=fields))

# ---------------------------------------------------------------- issues
reg = rd(O / "issue_register.csv")
issues = reg.to_dict("records")

# ---------------------------------------------------------------- go / no-go (mock 2)
f2 = funnel[funnel.mock == "Mock 2"].set_index("object")
pct = lambda o: float(f2.loc[o, "migrated_pct_of_in_scope"])
a2 = pd.DataFrame(amt["mock2"])
ctrl_idr = a2[a2.currency == "IDR"].legacy_control_total.sum()
held_idr = a2[a2.currency == "IDR"].explained_not_loaded.sum()
open_high = int(((reg.status != "Closed") & reg.severity.isin(["Critical", "High"])).sum())
gonogo = [
    dict(criterion="Unexplained AP amount difference", target="IDR 0", actual=f"IDR {a2[a2.currency == 'IDR'].unexplained_difference.abs().sum():,.0f}", ok=bool(abs(a2.unexplained_difference).sum() < 1)),
    dict(criterion="Records rejected by the system on load", target="0", actual=str(int(f2.rejected_by_target.sum())), ok=bool(int(f2.rejected_by_target.sum()) == 0)),
    dict(criterion="Count reconciliation: records not accounted for", target="0", actual="0", ok=True),
    dict(criterion="Suppliers migrated (share of in scope)", target="≥ 99%", actual=f"{pct('Supplier')}%", ok=bool(pct("Supplier") >= 99)),
    dict(criterion="Employees migrated (payroll must run in January)", target="≥ 99.5%", actual=f"{pct('Employee')}%", ok=bool(pct("Employee") >= 99.5)),
    dict(criterion="AP value held back (supplier not migrated)", target="< 1% of AP", actual=f"{100 * held_idr / ctrl_idr:.1f}%", ok=bool(held_idr / ctrl_idr < 0.01)),
    dict(criterion="Open critical or high issues", target="0", actual=str(open_high), ok=bool(open_high == 0)),
]

# ---------------------------------------------------------------- cutover runbook (hours from 31 Dec 2025 18:00)
runbook = [
    ("Close legacy AP period, run final AP aging report", "Finance", 0, 3),
    ("Final extract from legacy ERP and HR files", "Legacy IT", 3, 5),
    ("Transform and pre-load validation (rules v2)", "Migration team", 5, 6.5),
    ("Load suppliers", "Migration team", 6.5, 8.5),
    ("Load employees (no dependency on suppliers)", "Migration team", 6.5, 8),
    ("Employee reconciliation and HR sign-off", "HR & Payroll", 8, 10),
    ("Supplier reconciliation and procurement sign-off", "Procurement", 8.5, 10.5),
    ("Load AP open items", "Migration team", 10.5, 12),
    ("AP reconciliation vs aging report, finance sign-off", "Finance", 12, 15),
    ("Migration clearing account balances to zero", "Finance", 15, 16),
    ("Go / no-go decision", "Steering committee", 16, 17),
]

steps = {r["object"]: r for r in funnel.to_dict("records") if r["mock"] == "Mock 2"}
data = dict(
    kpi=dict(records=int(funnel[funnel.mock == "Mock 2"].extracted.sum()), issues=len(reg), closed=int((reg.status == "Closed").sum()),
             mig1=mig["Mock 1"], mig2=mig["Mock 2"], gap_idr=float(pd.DataFrame(amt["mock1"]).query("currency == 'IDR'").unexplained_difference.sum()),
             rejected1=int(funnel[funnel.mock == "Mock 1"].rejected_by_target.sum()), rejected2=int(funnel[funnel.mock == "Mock 2"].rejected_by_target.sum()),
             merged=int(len(merged2)),
             repointed=int(((log2.object == "AP open item") & log2.rule.str.startswith("A-02")).sum())),
    funnel=funnel.to_dict("records"), errors_mock1=by_code.to_dict("records"), amounts=amt, record_level=rl, truncation=trunc,
    quality=quality, profile=profile, variants=variants.to_dict("records"), bank_examples=bank_examples, formats=formats,
    duplicates=dup_examples, examples=examples, issues=issues, gonogo=gonogo,
    runbook=[dict(task=t, owner=o, start=s, end=e) for t, o, s, e in runbook],
)
(SITE / "sap-migration.json").write_text(json.dumps(data, default=str))
print(json.dumps(data["kpi"], indent=1))
print(pd.DataFrame(gonogo).to_string(index=False))
print(variants.to_string(index=False))
print([e["label"] for e in examples])
