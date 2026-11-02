"""
A small stand-in for the S/4HANA target system.

It receives the load files (in the layout of the Migration Cockpit staging templates), applies the
checks the real system applies on import, assigns business partner numbers, and returns:
  accepted records, rejected records with system messages, and a post-load extract
  (what a consultant would download from the system afterwards to reconcile).

The checks never change between mocks; only the quality of what we send changes.
"""
import re
import pandas as pd

D = None


def ref(root):
    global D
    D = {
        "banks": pd.read_csv(root / "data/reference/bank_master.csv", dtype=str),
        "cc": pd.read_csv(root / "data/reference/cost_centres.csv", dtype=str),
        "terms": pd.read_csv(root / "data/reference/payment_terms.csv", dtype=str),
        "recon": pd.read_csv(root / "data/reference/recon_accounts.csv", dtype=str),
        "company": pd.read_csv(root / "data/reference/company_codes.csv", dtype=str),
    }


COUNTRIES = {"ID", "SG", "CN", "JP", "DE"}
EMAIL = re.compile(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$")


def supplier_checks(r):
    """Return (code, message) for the first failing check, or None. Mirrors the import checks."""
    banks = set(zip(D["banks"].bank_country, D["banks"].bank_key))
    if not r["NAME_ORG1"]:
        return "SUP-E00", "Name 1 is a required field"
    if r["COUNTRY"] not in COUNTRIES:
        return "SUP-E01", f"Country/region key {r['COUNTRY']} does not exist"
    if not r["POST_CODE1"]:
        return "SUP-E03", "Postal code is a required field"
    if r["COUNTRY"] == "ID" and not re.fullmatch(r"\d{5}", r["POST_CODE1"]):
        return "SUP-E02", f"Postal code {r['POST_CODE1']} must have 5 digits for country ID"
    if r["COUNTRY"] == "ID" and not r["TAXNUM"]:
        return "SUP-E05", "Tax number (category ID1) is required for domestic suppliers"
    if r["COUNTRY"] == "ID" and not re.fullmatch(r"\d{16}", r["TAXNUM"]):
        return "SUP-E04", f"Tax number {r['TAXNUM']} has an invalid format (16 digits expected)"
    if not r["BANKN"]:
        return "SUP-E09", "Bank account is a required field"
    if not re.fullmatch(r"\d+", r["BANKN"]):
        return "SUP-E07", f"Bank account {r['BANKN']} contains invalid characters"
    if (r["BANKS"], r["BANKL"]) not in banks:
        return "SUP-E06", f"Bank key '{r['BANKL']}' does not exist for country {r['BANKS']}"
    if r["ZTERM"] not in set(D["terms"].payment_terms):
        return "SUP-E08", f"Payment terms '{r['ZTERM']}' not defined"
    if r["SMTP_ADDR"] and not EMAIL.match(r["SMTP_ADDR"]):
        return "SUP-E10", f"E-mail address {r['SMTP_ADDR']} is not valid"
    return None


def load_suppliers(lf, start=1000001):
    acc, rej = [], []
    nxt = start
    for r in lf.to_dict("records"):
        chk = supplier_checks(r)
        if chk:
            rej.append({**r, "error_code": chk[0], "message": chk[1]})
        else:
            acc.append({**r, "BP_NUMBER": str(nxt)})
            nxt += 1
    acc, rej = pd.DataFrame(acc), pd.DataFrame(rej)
    # post-load extract: the system stores Name 1 in 40 characters and the search term in 20
    ext = acc.copy()
    if len(ext):
        ext["NAME_ORG1"] = ext.NAME_ORG1.str[:40]
        ext["SORT1"] = ext.SORT1.str[:20]
    return acc, rej, ext


def ap_checks(r, bp_set, seen):
    if r["LIFNR"] not in bp_set:
        return "AP-E01", (f"Supplier {r['LIFNR']} does not exist" if r["LIFNR"]
                          else "Supplier does not exist (no S/4HANA number for the legacy supplier)")
    if r["BUKRS"] not in set(D["company"].company_code):
        return "AP-E05", f"Company code {r['BUKRS']} does not exist"
    if r["WAERS"] not in {"IDR", "USD"}:
        return "AP-E02", f"Currency '{r['WAERS']}' is not valid"
    if not r["BLDAT"]:
        return "AP-E03", "Document date is a required field"
    if not (r["WRBTR"] > 0):
        return "AP-E06", "Amount must be greater than zero"
    key = (r["BUKRS"], r["LIFNR"], r["XBLNR"], r["WRBTR"])
    if key in seen:
        return "AP-E04", f"Duplicate document: reference {r['XBLNR']} already posted for this supplier"
    seen.add(key)
    return None


def load_ap(lf, bp_set):
    acc, rej, seen = [], [], set()
    for r in lf.to_dict("records"):
        chk = ap_checks(r, bp_set, seen)
        (rej if chk else acc).append({**r, **({"error_code": chk[0], "message": chk[1]} if chk else {})})
    return pd.DataFrame(acc), pd.DataFrame(rej), pd.DataFrame(acc).copy()


def employee_checks(r, seen_nik):
    banks = set(D["banks"].bank_key)
    if r["KOSTL"] not in set(D["cc"].cost_centre):
        return "EMP-E02", f"Cost centre '{r['KOSTL']}' does not exist on key date"
    if r["GESCH"] not in {"M", "F"}:
        return "EMP-E01", f"Gender key '{r['GESCH']}' is not valid"
    if not r["GBDAT"] or not r["BEGDA"]:
        return "EMP-E09", "Date of birth and hire date are required"
    if pd.Timestamp(r["BEGDA"]) < pd.Timestamp(r["GBDAT"]) + pd.DateOffset(years=17):
        return "EMP-E06", "Hire date is less than 17 years after date of birth"
    if not re.fullmatch(r"\d{16}", r["NIK"]):
        return "EMP-E03", f"Personal ID (NIK) '{r['NIK']}' must have 16 digits"
    if r["NIK"] in seen_nik:
        return "EMP-E05", f"Personal ID {r['NIK']} is already assigned to personnel number {seen_nik[r['NIK']]}"
    if r["PTKP"] not in {"TK/0", "TK/1", "TK/2", "TK/3", "K/0", "K/1", "K/2", "K/3"}:
        return "EMP-E04", f"Tax status '{r['PTKP']}' is not valid"
    if not r["BANKN"]:
        return "EMP-E08", "Bank account is required for payroll"
    if r["BANKL"] not in banks:
        return "EMP-E07", f"Bank key '{r['BANKL']}' does not exist"
    seen_nik[r["NIK"]] = r["PERNR"]
    return None


def load_employees(lf):
    acc, rej, seen = [], [], {}
    for r in lf.to_dict("records"):
        chk = employee_checks(r, seen)
        (rej if chk else acc).append({**r, **({"error_code": chk[0], "message": chk[1]} if chk else {})})
    acc = pd.DataFrame(acc)
    ext = acc.copy()
    if len(ext):
        ext["ENAME"] = ext.ENAME.str[:40]
    return acc, pd.DataFrame(rej), ext
