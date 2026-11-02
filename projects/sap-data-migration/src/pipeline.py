"""
Migration pipeline: extract -> cleanse & transform -> deduplicate -> validate -> load -> reconcile.

  python src/pipeline.py mock1     rules v1, legacy extract 1
  python src/pipeline.py mock2     rules v2, extract 2 (incl. new records) + business corrections

Load order follows the object dependencies: suppliers first (AP items need the new supplier
numbers), then AP open items, then employees (need cost centres, already in the target).

Outputs per mock in outputs/<mock>/:
  load_files/          files in the layout of the S/4HANA migration templates
  preload_errors.csv   records stopped by our own validation before load
  load_errors.csv      records rejected by the target system on import
  cleansing_log.csv    every value changed, with the rule that changed it
  key_mapping.csv      legacy key -> S/4HANA key (incl. merged duplicates)
  recon_*.csv          count, amount and record-level reconciliation
"""
import sys
import json
from pathlib import Path
import numpy as np
import pandas as pd
import rules as R
import target as T

ROOT = Path(__file__).resolve().parents[1]
T.ref(ROOT)
BANKS = pd.read_csv(ROOT / "data/reference/bank_master.csv", dtype=str)
BANK_SET = set(zip(BANKS.bank_country, BANKS.bank_key))
CURMAP = {"IDR": "IDR", "USD": "USD", "RP": "IDR", "US$": "USD"}   # for reporting only


def read(name, delta):
    df = pd.read_csv(ROOT / f"data/legacy/{name}.csv", dtype=str, keep_default_na=False)
    if delta:
        df = pd.concat([df, pd.read_csv(ROOT / f"data/legacy_delta/{name}.csv", dtype=str, keep_default_na=False)], ignore_index=True)
    return df


class Log:
    def __init__(self):
        self.rows = []

    def __call__(self, obj, key, field, old, new, rule):
        if str(old) != str(new):
            self.rows.append(dict(object=obj, legacy_key=key, field=field, old_value=old, new_value=new, rule=rule))


def run(mock):
    c = R.cfg("v2" if mock == "mock2" else "v1")
    v2 = c["v2"]
    out = ROOT / "outputs" / mock
    (out / "load_files").mkdir(parents=True, exist_ok=True)
    log = Log()
    pre_err, fate = [], []          # fate: one row per legacy record -> where it ended up

    vend, ap, emp = read("vendors", v2), read("ap_open_items", v2), read("employees", v2)
    extracted = {"Supplier": len(vend), "AP open item": len(ap), "Employee": len(emp)}

    # ---------------------------------------------------------------- business corrections (mock 2)
    if v2:
        corr = pd.read_csv(ROOT / "data/business_corrections.csv", dtype=str)
        for obj, df, key in [("Supplier", vend, "vendor_code"), ("Employee", emp, "emp_no")]:
            idx = {k: i for i, k in enumerate(df[key])}
            for r in corr[corr.object == obj].itertuples():
                if r.legacy_key in idx:
                    i = idx[r.legacy_key]
                    log(obj, r.legacy_key, r.field, df.at[i, r.field], r.corrected_value, "BUS-01 business correction")
                    df.at[i, r.field] = r.corrected_value

    # ================================================================ SUPPLIERS
    has_items = set(ap.vendor_code)
    rows = []
    for r in vend.to_dict("records"):
        k = r["vendor_code"]
        in_scope = r["status"] == "Active" or (v2 and k in has_items)
        if not in_scope:
            fate.append(("Supplier", k, "Out of scope", "S-SUP-01 inactive, no open items" if v2 else "S-SUP-01 inactive"))
            continue
        name = R.legal_form_first(r["vendor_name"]) if v2 else R.clean_ws(r["vendor_name"])
        log("Supplier", k, "vendor_name", r["vendor_name"], name, "R-SUP-01 name cleansing")
        n1, n2 = R.split_name(name) if v2 else (name, "")
        if n2:
            log("Supplier", k, "NAME_ORG2", "", n2, "R-SUP-02 split names over 40 characters")
        ctry_raw = R.clean_ws(r["country"]).upper()
        ctry = c["country"].get(ctry_raw, ctry_raw)
        log("Supplier", k, "country", r["country"], ctry, "R-SUP-04 country to ISO code")
        postal = R.clean_ws(r["postal_code"])
        if v2 and postal.endswith(".0"):
            postal = postal[:-2]
        log("Supplier", k, "postal_code", r["postal_code"], postal, "R-SUP-05 postal code format")
        tax = R.digits(r["npwp"])
        if len(tax) == 15:
            tax = "0" + tax
        log("Supplier", k, "npwp", r["npwp"], tax, "R-SUP-06 NPWP to 16 digits")
        if ctry in R.FOREIGN:
            tax = ""
        bkey = R.bank_key(r["bank_name"], v2)
        log("Supplier", k, "bank_name", r["bank_name"], bkey, "R-SUP-07 bank name to bank key")
        bacct = R.digits(r["bank_account"]) if v2 else r["bank_account"].strip()
        log("Supplier", k, "bank_account", r["bank_account"], bacct, "R-SUP-08 bank account digits only")
        tr = r["payment_terms"].strip()
        if v2:
            terms = R.DEFAULT_TERMS if not tr else c["terms"].get(tr.upper(), "")
        else:
            terms = c["terms"].get(tr, "")
        log("Supplier", k, "payment_terms", r["payment_terms"], terms, "R-SUP-09 payment terms mapping")
        email = r["email"].strip().lower()
        if v2 and email and not R.EMAIL_RE.match(email):
            log("Supplier", k, "email", r["email"], "", "R-SUP-10 invalid e-mail removed")
            email = ""
        phone = R.phone_e164(r["phone"])
        log("Supplier", k, "phone", r["phone"], phone, "R-SUP-11 phone to +62 format")
        foreign = ctry in R.FOREIGN
        rows.append(dict(
            LEGACY_KEY=k, BU_GROUP="SUPF" if foreign else "SUPD", NAME_ORG1=n1, NAME_ORG2=n2,
            SORT1=R.name_core(name)[:20], STREET=R.clean_ws(r["address"]), POST_CODE1=postal, CITY1=R.clean_ws(r["city"]),
            COUNTRY=ctry, LANGU="EN", TELNR=phone, SMTP_ADDR=email, TAXTYPE="ID1" if not foreign else "", TAXNUM=tax,
            BANKS=R.BANK_COUNTRY.get(bkey, "ID"), BANKL=bkey, BANKN=bacct, BUKRS=R.COMPANY[r["company"]],
            AKONT="21200000" if foreign else "21100000", ZTERM=terms, _created=r["created_on"], _core=R.name_core(name)))
    sup = pd.DataFrame(rows)

    # ---------------------------------------------------------------- duplicates
    parent = {k: k for k in sup.LEGACY_KEY}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    if v2:
        for _, g in sup[sup.TAXNUM != ""].groupby("TAXNUM"):           # D-SUP-01a same NPWP
            ks = list(g.LEGACY_KEY)
            for k in ks[1:]:
                union(ks[0], k)
        for _, g in sup.groupby(["CITY1", sup._core.str[:4]]):           # D-SUP-01b similar name, same city
            rec = list(zip(g.LEGACY_KEY, g._core))
            for i in range(len(rec)):
                for j in range(i + 1, len(rec)):
                    if R.similar(rec[i][1], rec[j][1]) >= 0.92:
                        union(rec[i][0], rec[j][0])
    else:
        for _, g in sup.groupby(sup.NAME_ORG1.str.upper()):            # D-SUP-01 v1: exact name only
            ks = list(g.LEGACY_KEY)
            for k in ks[1:]:
                union(ks[0], k)
    sup["_group"] = [find(k) for k in sup.LEGACY_KEY]
    sup = sup.sort_values(["_group", "_created"])
    survivors, merged = [], {}
    for gkey, g in sup.groupby("_group", sort=False):
        s = g.iloc[0].copy()                                            # oldest record survives
        for _, other in g.iloc[1:].iterrows():                          # D-SUP-02 survivorship: fill gaps
            for f in ["TAXNUM", "BANKN", "BANKL", "POST_CODE1", "SMTP_ADDR", "TELNR", "ZTERM"]:
                if not s[f] and other[f]:
                    log("Supplier", s.LEGACY_KEY, f, f"(blank; from {other.LEGACY_KEY})", other[f], "D-SUP-02 filled from duplicate")
                    s[f] = other[f]
            merged[other.LEGACY_KEY] = s.LEGACY_KEY
            fate.append(("Supplier", other.LEGACY_KEY, "Merged duplicate", f"D-SUP-01 merged into {s.LEGACY_KEY}"))
        survivors.append(s)
    sup = pd.DataFrame(survivors)

    # ---------------------------------------------------------------- pre-load validation
    def prevalidate_sup(r):
        if not v2:                                                      # v1: required fields only
            return None if (r["NAME_ORG1"] and r["COUNTRY"] and r["CITY1"]) else ("SUP-E00", "Required field missing")
        return T.supplier_checks(r)

    lf_rows = []
    for r in sup.to_dict("records"):
        chk = prevalidate_sup(r)
        if chk:
            pre_err.append(dict(object="Supplier", legacy_key=r["LEGACY_KEY"], error_code=chk[0], message=chk[1]))
            fate.append(("Supplier", r["LEGACY_KEY"], "Stopped by pre-load validation", chk[0]))
        else:
            lf_rows.append(r)
    sup_lf = pd.DataFrame(lf_rows)
    cols = [c_ for c_ in sup_lf.columns if not c_.startswith("_")]
    sup_lf = sup_lf[cols]
    sup_lf.to_csv(out / "load_files/supplier.csv", index=False)
    s_acc, s_rej, s_ext = T.load_suppliers(sup_lf)
    for r in s_rej.to_dict("records"):
        fate.append(("Supplier", r["LEGACY_KEY"], "Rejected by target", r["error_code"]))
    for r in s_acc.to_dict("records"):
        fate.append(("Supplier", r["LEGACY_KEY"], "Loaded", ""))
    keymap = dict(zip(s_acc.LEGACY_KEY, s_acc.BP_NUMBER))
    keymap_all = {**keymap, **{d: keymap[s] for d, s in merged.items() if s in keymap}}
    terms_of = dict(zip(s_acc.BP_NUMBER, s_acc.ZTERM))

    # ================================================================ AP OPEN ITEMS
    ap_rows = []
    if v2:
        dmask = ap.duplicated(keep="first")
        for k in ap[dmask].doc_no:
            fate.append(("AP open item", k, "Removed duplicate line", "A-09 exact duplicate in extract"))
        ap = ap[~dmask]
    for r in ap.to_dict("records"):
        k = r["doc_no"]
        amt = R.parse_amount_v2(r["amount"]) if v2 else R.parse_amount_v1(r["amount"])
        log("AP open item", k, "amount", r["amount"], amt, "A-03 amount parsing")
        if amt == 0:
            fate.append(("AP open item", k, "Out of scope", "A-10 zero amount"))
            ap_rows.append(None)
            continue
        cur_raw = r["currency"].strip().upper()
        cur = c["currency"].get(cur_raw, r["currency"].strip())
        log("AP open item", k, "currency", r["currency"], cur, "A-04 currency code")
        d = R.parse_date(r["doc_date"], v2)
        log("AP open item", k, "doc_date", r["doc_date"], "" if pd.isna(d) else d.strftime("%Y-%m-%d"), "A-05 date parsing")
        bp = keymap_all.get(r["vendor_code"], "")
        if r["vendor_code"] in merged and bp:
            log("AP open item", k, "vendor_code", r["vendor_code"], bp, "A-02 supplier via key mapping (merged duplicate)")
        ap_rows.append(dict(LEGACY_KEY=k, BUKRS=R.COMPANY[r["company"]], LIFNR=bp, BLART="KR" if amt > 0 else "KG",
                            BLDAT="" if pd.isna(d) else d.strftime("%Y-%m-%d"), BUDAT=R.CUTOFF.strftime("%Y-%m-%d"),
                            XBLNR=r["invoice_ref"], WAERS=cur, WRBTR=round(abs(amt), 2), SIGN=1 if amt > 0 else -1,
                            ZFBDT="" if pd.isna(d) else d.strftime("%Y-%m-%d"), ZTERM=terms_of.get(bp, ""),
                            SGTXT=r["text"], HKONT_OFFSET="19999999", _legacy_vendor=r["vendor_code"]))
    apt = pd.DataFrame([x for x in ap_rows if x])
    lf_rows = []
    for r in apt.to_dict("records"):
        if v2:
            if not r["LIFNR"]:
                chk = ("AP-H01", "Held: supplier not migrated (see supplier errors)")
            elif r["WAERS"] not in {"IDR", "USD"}:
                chk = ("AP-E02", "Currency not valid")
            elif not r["BLDAT"]:
                chk = ("AP-E03", "Document date missing")
            else:
                chk = None
        else:
            chk = None if r["BUKRS"] and r["XBLNR"] else ("AP-E00", "Required field missing")
        if chk:
            pre_err.append(dict(object="AP open item", legacy_key=r["LEGACY_KEY"], error_code=chk[0], message=chk[1]))
            fate.append(("AP open item", r["LEGACY_KEY"], "Stopped by pre-load validation", chk[0]))
        else:
            lf_rows.append(r)
    ap_lf = pd.DataFrame(lf_rows)
    ap_lf[[c_ for c_ in ap_lf.columns if not c_.startswith("_")]].to_csv(out / "load_files/ap_open_items.csv", index=False)
    a_acc, a_rej, a_ext = T.load_ap(ap_lf, set(s_acc.BP_NUMBER))
    for r in a_rej.to_dict("records"):
        fate.append(("AP open item", r["LEGACY_KEY"], "Rejected by target", r["error_code"]))
    for r in a_acc.to_dict("records"):
        fate.append(("AP open item", r["LEGACY_KEY"], "Loaded", ""))

    # ================================================================ EMPLOYEES
    erows = []
    for r in emp.to_dict("records"):
        k = r["emp_no"]
        term = R.parse_date(r["termination_date"], True) if r["termination_date"] else pd.NaT
        if v2 and r["status"] != "Active" and (pd.isna(term) or term < pd.Timestamp("2025-01-01")):
            fate.append(("Employee", k, "Out of scope", "S-EMP-01 left before 2025"))
            continue
        name = R.clean_ws(r["full_name"]).title()
        log("Employee", k, "full_name", r["full_name"], name, "E-01 name cleansing")
        g = c["gender"].get(r["gender"].strip().upper(), r["gender"].strip())
        log("Employee", k, "gender", r["gender"], g, "E-02 gender key")
        dob, hire = R.parse_date(r["birth_date"], v2), R.parse_date(r["hire_date"], v2)
        log("Employee", k, "birth_date", r["birth_date"], "" if pd.isna(dob) else dob.strftime("%Y-%m-%d"), "E-03 date parsing")
        log("Employee", k, "hire_date", r["hire_date"], "" if pd.isna(hire) else hire.strftime("%Y-%m-%d"), "E-03 date parsing")
        cc = c["dept"].get(r["department"].strip(), "")
        log("Employee", k, "department", r["department"], cc, "E-04 department to cost centre")
        nik = R.digits(r["nik_ktp"])
        ptkp = r["tax_status"].strip().upper().replace("-", "/")
        if v2:
            if "/" not in ptkp:
                ptkp = ptkp[:-1] + "/" + ptkp[-1]
        log("Employee", k, "tax_status", r["tax_status"], ptkp, "E-06 PTKP tax status")
        bkey = R.bank_key(r["bank_name"], v2)
        log("Employee", k, "bank_name", r["bank_name"], bkey, "E-07 bank name to bank key")
        erows.append(dict(PERNR=k.zfill(8), LEGACY_KEY=k, ENAME=name, GESCH=g,
                          GBDAT="" if pd.isna(dob) else dob.strftime("%Y-%m-%d"), BEGDA="" if pd.isna(hire) else hire.strftime("%Y-%m-%d"),
                          STAT="Active" if r["status"] == "Active" else "Withdrawn",
                          ENDDA="" if pd.isna(term) else term.strftime("%Y-%m-%d"),
                          BUKRS="ID10" if cc.startswith("1") else ("ID20" if cc.startswith("2") else ""), KOSTL=cc,
                          PLANS_TXT=r["position"], NIK=nik, NPWP=("0" + R.digits(r["npwp"])) if len(R.digits(r["npwp"])) == 15 else R.digits(r["npwp"]),
                          PTKP=ptkp, BANKL=bkey, BANKN=R.digits(r["bank_account"]), USRID_MAIL=r["email"].lower(),
                          MOBILE=R.phone_e164(r["mobile"]), PREV_PERNR="", _hire=hire))
    et = pd.DataFrame(erows)
    if v2:                                                               # D-EMP-01 rehires: one person, one record
        valid = et[et.NIK.str.len() == 16]
        for nik, g in valid.groupby("NIK"):
            if len(g) > 1:
                g = g.sort_values("_hire")
                keep, old = g.iloc[-1], g.iloc[:-1]
                et.loc[et.PERNR == keep.PERNR, "PREV_PERNR"] = ",".join(old.PERNR)
                for o in old.itertuples():
                    fate.append(("Employee", o.LEGACY_KEY, "Merged duplicate", f"D-EMP-01 rehire, kept {keep.LEGACY_KEY}"))
                    log("Employee", keep.LEGACY_KEY, "PREV_PERNR", "", o.PERNR, "D-EMP-01 rehire linked to previous number")
                et = et[~et.PERNR.isin(old.PERNR)]
    lf_rows, seen = [], {}
    for r in et.to_dict("records"):
        chk = T.employee_checks(r, seen) if v2 else (None if r["ENAME"] and r["PERNR"] else ("EMP-E00", "Required field missing"))
        if chk:
            pre_err.append(dict(object="Employee", legacy_key=r["LEGACY_KEY"], error_code=chk[0], message=chk[1]))
            fate.append(("Employee", r["LEGACY_KEY"], "Stopped by pre-load validation", chk[0]))
        else:
            lf_rows.append(r)
    emp_lf = pd.DataFrame(lf_rows)
    emp_lf = emp_lf[[c_ for c_ in emp_lf.columns if not c_.startswith("_")]]
    emp_lf.to_csv(out / "load_files/employee.csv", index=False)
    e_acc, e_rej, e_ext = T.load_employees(emp_lf)
    for r in e_rej.to_dict("records"):
        fate.append(("Employee", r["LEGACY_KEY"], "Rejected by target", r["error_code"]))
    for r in e_acc.to_dict("records"):
        fate.append(("Employee", r["LEGACY_KEY"], "Loaded", ""))

    # ================================================================ outputs
    fate = pd.DataFrame(fate, columns=["object", "legacy_key", "outcome", "reason"])
    fate.to_csv(out / "record_fate.csv", index=False)
    pd.DataFrame(pre_err, columns=["object", "legacy_key", "error_code", "message"]).to_csv(out / "preload_errors.csv", index=False)
    parts = [x.assign(object=o) for o, x in [("Supplier", s_rej), ("AP open item", a_rej), ("Employee", e_rej)] if len(x)]
    load_err = pd.concat(parts)[["object", "LEGACY_KEY", "error_code", "message"]].rename(columns={"LEGACY_KEY": "legacy_key"}) if parts \
        else pd.DataFrame(columns=["object", "legacy_key", "error_code", "message"])
    load_err.to_csv(out / "load_errors.csv", index=False)
    pd.DataFrame(log.rows).to_csv(out / "cleansing_log.csv", index=False)
    pd.DataFrame([dict(object="Supplier", legacy_key=k, s4_key=v, note="merged duplicate" if k in merged else "")
                  for k, v in keymap_all.items()] +
                 [dict(object="Employee", legacy_key=r["LEGACY_KEY"], s4_key=r["PERNR"], note="") for r in e_acc.to_dict("records")]
                 ).to_csv(out / "key_mapping.csv", index=False)
    s_ext.to_csv(out / "target_extract_supplier.csv", index=False)
    a_ext.to_csv(out / "target_extract_ap.csv", index=False)
    e_ext.to_csv(out / "target_extract_employee.csv", index=False)

    # ---------------------------------------------------------------- reconciliation
    # 1. counts: every extracted record must end up in exactly one outcome
    cnt = fate.groupby(["object", "outcome"]).size().unstack(fill_value=0)
    cnt["extracted"] = cnt.index.map(extracted)
    cnt["accounted"] = cnt.drop(columns="extracted").sum(axis=1)
    cnt["difference"] = cnt.extracted - cnt.accounted
    cnt.reset_index().to_csv(out / "recon_counts.csv", index=False)

    # 2. AP amounts vs the legacy AP aging report (finance control totals)
    ctrl = pd.read_csv(ROOT / ("data/legacy_delta" if v2 else "data/legacy") / "ap_aging_report.csv").set_index(["company_code", "currency"]).total_amount
    parsed = {r["LEGACY_KEY"]: r["WRBTR"] * r["SIGN"] for r in apt.to_dict("records")}
    zero_items = set(fate[(fate.object == "AP open item") & (fate.reason == "A-10 zero amount")].legacy_key)
    loaded_amt = a_acc.assign(v=a_acc.WRBTR * a_acc.SIGN).groupby(["BUKRS", "WAERS"]).v.sum() if len(a_acc) else pd.Series(dtype=float)
    info = {r["LEGACY_KEY"]: (r["BUKRS"], CURMAP.get(r["WAERS"].upper(), r["WAERS"])) for r in apt.to_dict("records")}
    nl = fate[(fate.object == "AP open item") & (fate.outcome.isin(["Stopped by pre-load validation", "Rejected by target"]))]
    not_loaded = nl[nl.reason != "AP-E04"].legacy_key.drop_duplicates()   # rejected duplicate lines are not in the control total
    expl_df = pd.DataFrame([dict(company_code=info[k][0], currency=info[k][1], v=parsed.get(k, 0.0)) for k in not_loaded if k in info])
    expl_g = expl_df.groupby(["company_code", "currency"]).v.sum() if len(expl_df) else pd.Series(dtype=float)
    rec = pd.DataFrame({"legacy_control_total": ctrl})
    rec["loaded_in_s4"] = [loaded_amt.get(i, 0.0) for i in rec.index]
    rec["explained_not_loaded"] = [expl_g.get(i, 0.0) for i in rec.index]
    rec["unexplained_difference"] = rec.legacy_control_total - rec.loaded_in_s4 - rec.explained_not_loaded
    rec = rec.round(2).reset_index()
    rec.to_csv(out / "recon_ap_amounts.csv", index=False)

    # 3. record level: values sent vs values stored in the target
    def compare(lf, ext, key, fields):
        m = lf.merge(ext, on=key, suffixes=("_sent", "_s4"))
        res = []
        for f in fields:
            a, b = m[f + "_sent"].astype(str), m[f + "_s4"].astype(str)
            res.append(dict(field=f, compared=len(m), mismatches=int((a != b).sum())))
        return res

    rl = [dict(object="Supplier", **x) for x in compare(sup_lf, s_ext, "LEGACY_KEY", ["NAME_ORG1", "SORT1", "TAXNUM", "BANKN", "ZTERM"])] + \
         [dict(object="AP open item", **x) for x in compare(ap_lf, a_ext, "LEGACY_KEY", ["WRBTR", "WAERS", "BLDAT"])] + \
         [dict(object="Employee", **x) for x in compare(emp_lf, e_ext, "PERNR", ["ENAME", "KOSTL", "NIK", "BANKN"])]
    pd.DataFrame(rl).to_csv(out / "recon_record_level.csv", index=False)

    # 4. answer-key checks (not available in a real project: used here to prove the rules work)
    key = pd.read_csv(ROOT / "data/_answer_key/injected_issues.csv", dtype=str)
    dups = key[key.issue.str.startswith("Duplicate of")]
    dups = dups[dups.legacy_key.isin(set(vend.vendor_code))]
    entity = {d: o for d, o in zip(dups.legacy_key, dups.issue.str[-6:])}
    ent = lambda x: entity.get(x, x)
    survivor_of = lambda x: merged.get(x, x)
    found = sum(1 for d, o in entity.items() if survivor_of(d) == survivor_of(o))
    false_merge = sum(1 for d, s_ in merged.items() if ent(d) != ent(s_))
    tamt = pd.read_csv(ROOT / "data/_answer_key/ap_true_amounts.csv", dtype={"doc_no": str}).drop_duplicates("doc_no").set_index("doc_no")["_amount_true"]
    ok = a_acc.assign(v=a_acc.WRBTR * a_acc.SIGN, t=a_acc.LEGACY_KEY.map(tamt)) if len(a_acc) else None
    quality = dict(duplicates_planted=len(dups), duplicates_found=found, false_merges=int(false_merge),
                   ap_amount_exact_pct=round(100 * float((abs(ok.v - ok.t) < 0.005).mean()), 2) if ok is not None else 0)
    (out / "quality_check.json").write_text(json.dumps(quality, indent=1))

    print(f"\n===== {mock} (rules {c['version']}) =====")
    print(cnt.to_string())
    print(rec.to_string(index=False))
    print(pd.DataFrame(rl).to_string(index=False))
    print(quality)
    print("load errors:", load_err.error_code.value_counts().to_dict() if len(load_err) else {})
    print("pre-load errors:", pd.DataFrame(pre_err).error_code.value_counts().to_dict() if pre_err else {})


if __name__ == "__main__":
    for m in (sys.argv[1:] or ["mock1", "mock2"]):
        run(m)
