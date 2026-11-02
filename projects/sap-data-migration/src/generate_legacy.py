"""
Generate a SIMULATED legacy landscape for an SAP S/4HANA data migration.

Company (fictional): a mid-size Indonesian manufacturing group with two company codes,
moving from a legacy ERP (finance) and HR spreadsheets to SAP S/4HANA on 1 Jan 2026.

  data/legacy/vendors.csv          supplier master from the legacy ERP
  data/legacy/ap_open_items.csv    open accounts-payable items at the cut-off date (31 Dec 2025)
  data/legacy/employees.csv        HR master kept in spreadsheets
  data/legacy_delta/*.csv          records created between the mock 1 and mock 2 extracts
  data/reference/*.csv             target S/4HANA configuration (banks, cost centres, payment terms ...)
  data/business_corrections.csv    fixes supplied by business data owners after mock 1
  data/_answer_key/injected_issues.csv   every data problem planted on purpose (used only to score detection)

Every name, number and identifier is simulated. The legacy data is made messy on purpose:
duplicates, inconsistent formats, empty mandatory fields and values that only make sense to
the people who typed them.

Run:  python src/generate_legacy.py
"""
from pathlib import Path
import numpy as np
import pandas as pd

rng = np.random.default_rng(2026)
ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data"
for sub in ["legacy", "legacy_delta", "reference", "_answer_key"]:
    (D / sub).mkdir(parents=True, exist_ok=True)

issues = []                                              # answer key


def flag(obj, key, issue):
    issues.append(dict(object=obj, legacy_key=key, issue=issue))


def pick(seq, p=None):
    return seq[rng.choice(len(seq), p=p)]


def wpick(seq, decay=0.5):
    """Pick with geometrically falling weights: the first spelling is the most common."""
    w = decay ** np.arange(len(seq))
    return seq[rng.choice(len(seq), p=w / w.sum())]


# ============================================================ reference (target config)
BANKS = [  # bank country, bank key, bank name, legacy spellings
    ("ID", "0140397", "Bank Central Asia", ["BCA", "Bank Central Asia", "B.C.A.", "PT Bank Central Asia Tbk", "bca"]),
    ("ID", "0080017", "Bank Mandiri", ["Mandiri", "Bank Mandiri", "BANK MANDIRI (PERSERO)", "Bk Mandiri"]),
    ("ID", "0090010", "Bank Negara Indonesia", ["BNI", "Bank BNI", "Bank Negara Indonesia", "B N I"]),
    ("ID", "0020307", "Bank Rakyat Indonesia", ["BRI", "Bank BRI", "Bank Rakyat Indonesia"]),
    ("ID", "0110042", "Bank Danamon", ["Danamon", "Bank Danamon Indonesia"]),
    ("ID", "0220026", "CIMB Niaga", ["CIMB Niaga", "CIMB", "Bank CIMB Niaga"]),
    ("ID", "0130000", "Bank Permata", ["Permata", "Bank Permata", "PermataBank"]),
    ("SG", "DBSSSGSG", "DBS Bank", ["DBS", "DBS Bank Ltd"]),
    ("CN", "BKCHCNBJ", "Bank of China", ["Bank of China", "BOC"]),
    ("JP", "MHCBJPJT", "Mizuho Bank", ["Mizuho", "Mizuho Bank"]),
    ("DE", "DEUTDEFF", "Deutsche Bank", ["Deutsche Bank", "Deutsche Bank AG"]),
]
pd.DataFrame([b[:3] for b in BANKS], columns=["bank_country", "bank_key", "bank_name"]).to_csv(D / "reference/bank_master.csv", index=False)

COMPANY = {"NKM": ("ID10", "PT Nusantara Karya Manufaktur"), "NKL": ("ID20", "PT Nusantara Karya Logistik")}
pd.DataFrame([(v[0], v[1], "IDR", "ID") for v in COMPANY.values()],
             columns=["company_code", "name", "currency", "country"]).to_csv(D / "reference/company_codes.csv", index=False)

TERMS = [("Z000", "Due immediately", 0), ("Z014", "14 days net", 14), ("Z030", "30 days net", 30),
         ("Z045", "45 days net", 45), ("Z060", "60 days net", 60), ("Z090", "90 days net", 90)]
pd.DataFrame(TERMS, columns=["payment_terms", "description", "days"]).to_csv(D / "reference/payment_terms.csv", index=False)

RECON = [("ID10", "21100000", "Trade payables - domestic"), ("ID10", "21200000", "Trade payables - foreign"),
         ("ID20", "21100000", "Trade payables - domestic"), ("ID20", "21200000", "Trade payables - foreign")]
pd.DataFrame(RECON, columns=["company_code", "recon_account", "description"]).to_csv(D / "reference/recon_accounts.csv", index=False)

# department (as typed in HR spreadsheets) -> cost centre; some departments were renamed in 2024
COST_CENTRES = [
    ("ID10", "1010100", "Production Line 1", ["Production 1", "Produksi 1", "PROD LINE 1"]),
    ("ID10", "1010200", "Production Line 2", ["Production 2", "Produksi 2", "PROD LINE 2"]),
    ("ID10", "1020100", "Quality Control", ["QC", "Quality Control", "Quality"]),
    ("ID10", "1030100", "Maintenance", ["Maintenance", "Maint", "Engineering Maintenance"]),
    ("ID10", "1040100", "Procurement", ["Purchasing", "Procurement", "Pembelian"]),
    ("ID10", "1050100", "Finance & Accounting", ["Finance", "Accounting", "FAT", "Finance & Accounting"]),
    ("ID10", "1060100", "Human Resources", ["HR", "HRD", "Human Resources", "Personalia"]),
    ("ID10", "1070100", "Information Technology", ["IT", "MIS", "Information Technology"]),
    ("ID20", "2010100", "Logistics & Warehouse", ["Logistics", "Warehouse", "Gudang", "Logistics & Warehouse"]),
    ("ID20", "2020100", "Transport", ["Transport", "Fleet", "Transportasi"]),
    ("ID20", "2030100", "Sales Administration", ["Sales Admin", "Sales Administration", "Marketing Admin"]),
    ("ID20", "2040100", "General Affairs", ["GA", "General Affair", "General Affairs", "Umum"]),
]
pd.DataFrame([c[:3] for c in COST_CENTRES], columns=["company_code", "cost_centre", "name"]).to_csv(D / "reference/cost_centres.csv", index=False)
RENAMED = {"PPIC": "1010100", "Warehouse Spareparts": "2010100", "Engineering": "1030100"}   # old names, not in v1 mapping

# ============================================================ vendors
W1 = ["Sinar", "Mitra", "Karya", "Cahaya", "Prima", "Sentosa", "Mega", "Bintang", "Surya", "Indo", "Tunas", "Duta",
      "Global", "Sumber", "Anugerah", "Bumi", "Jaya", "Mulia", "Citra", "Harapan", "Putra", "Graha", "Nusa", "Samudra"]
W2 = ["Teknik", "Logam", "Plastik", "Kimia", "Elektrik", "Mesin", "Packaging", "Trans", "Baja", "Hidrolik",
      "Industri", "Persada", "Makmur", "Abadi", "Lestari", "Sejahtera", "Mandiri", "Perkasa", "Utama", "Gemilang"]
W3 = ["Abadi", "Mandiri", "Sejahtera", "Utama", "Perkasa", "Jaya", "Indonesia", "Nusantara", "Makmur", "Lestari"]
LONG_TAIL = ["Engineering and Industrial Supplies", "Distribusi Suku Cadang dan Peralatan Industri",
             "International Trading and Logistics Services", "Manufacturing Solutions and Technical Services"]
CITIES = [("Jakarta Utara", "141", "Jl. Yos Sudarso"), ("Bekasi", "175", "Jl. Industri Selatan"), ("Cikarang", "175", "Jl. Jababeka Raya"),
          ("Karawang", "413", "Jl. Surya Utama"), ("Tangerang", "151", "Jl. Gatot Subroto Km 5"), ("Surabaya", "601", "Jl. Rungkut Industri"),
          ("Bandung", "402", "Jl. Soekarno Hatta"), ("Semarang", "501", "Jl. Kawasan Industri Candi"), ("Batam", "294", "Jl. Raya Batamindo"),
          ("Medan", "202", "Jl. Kawasan Industri Medan"), ("Jakarta Timur", "139", "Jl. Pulogadung Raya")]
FOREIGN = [("SG", "Singapore", "Pte Ltd"), ("CN", "Shanghai", "Co., Ltd"), ("JP", "Osaka", "Corporation"), ("DE", "Stuttgart", "GmbH")]
TERM_VARIANTS = {"Z000": ["COD", "Cash", "0 days"], "Z014": ["14 hari", "NET 14", "14 days"],
                 "Z030": ["NET 30", "30 Days", "30 hari", "N30", "30"], "Z045": ["NET 45", "45 days"],
                 "Z060": ["60 days", "NET 60", "60 hari"], "Z090": ["90 days", "NET 90"]}
COUNTRY_VARIANTS = ["Indonesia", "ID", "INDONESIA", "indonesia ", "INDO", "IDN"]
COUNTRY_P = [0.42, 0.30, 0.13, 0.06, 0.05, 0.04]


def npwp15():
    return "".join(str(x) for x in rng.integers(0, 10, 15))


def fmt_npwp(n):
    style = rng.choice(5, p=[0.45, 0.25, 0.1, 0.12, 0.08])
    if style == 0:
        return f"{n[:2]}.{n[2:5]}.{n[5:8]}.{n[8]}-{n[9:12]}.{n[12:]}"
    if style == 1:
        return n
    if style == 2:
        return f"{n[:2]} {n[2:5]} {n[5:8]} {n[8]} {n[9:12]} {n[12:]}"
    if style == 3:
        return "0" + n                                  # already in the new 16-digit format
    return n[:2] + "." + n[2:5] + "." + n[5:8] + "." + n[8] + "-" + n[9:12] + "." + n[12:] + " "


USED_NAMES = set()


def make_vendors(n, start, prefix="V"):
    rows, truth = [], []
    for k in range(n):
        vid = f"{prefix}{start + k:05d}"
        foreign = rng.random() < 0.06
        if foreign:
            cc, city, suffix = FOREIGN[rng.integers(len(FOREIGN))]
            base = f"{pick(W1)} {pick(W2)} {suffix}"
            while base in USED_NAMES:
                base = f"{pick(W1)} {pick(W2)} {pick(W3)} {suffix}"
            USED_NAMES.add(base)
            name, npwp, postal, street = base, "", str(rng.integers(10000, 99999)), "Industrial Road " + str(rng.integers(1, 200))
            bank = [b for b in BANKS if b[0] == cc][0]
        else:
            cc = "ID"
            city, pre, st = CITIES[rng.integers(len(CITIES))]
            long = rng.random() < 0.05
            core = f"{pick(W1)} {pick(W2)} {pick(W3)}" + (f" {pick(LONG_TAIL)}" if long else "")
            while core in USED_NAMES:
                core = f"{pick(W1)} {pick(W2)} {pick(W3)}" + (f" {pick(LONG_TAIL)}" if long else "")
            USED_NAMES.add(core)
            legal = "PT" if rng.random() < 0.85 else "CV"
            name = f"{legal} {core}"
            npwp = npwp15()
            postal = pre + str(rng.integers(10, 99))
            street = f"{st} No. {rng.integers(1, 250)}"
            bank = BANKS[rng.choice(7, p=[0.32, 0.25, 0.15, 0.12, 0.06, 0.06, 0.04])]
        term = pick(list(TERM_VARIANTS), p=[0.05, 0.12, 0.45, 0.15, 0.18, 0.05])
        truth.append(dict(vendor=vid, name=name, country=cc, city=city, npwp=npwp, bank_key=bank[1], term=term))
        rows.append(dict(
            vendor_code=vid, vendor_name=name, address=street, city=city, postal_code=postal,
            country=pick(COUNTRY_VARIANTS, p=COUNTRY_P) if cc == "ID" else cc, npwp=fmt_npwp(npwp) if npwp else "",
            bank_name=wpick(bank[3], 0.55), bank_account=str(rng.integers(10**9, 10**10)),
            payment_terms=wpick(TERM_VARIANTS[term], 0.45),
            phone=pick([f"021-{rng.integers(5000000, 8999999)}", f"+62 21 {rng.integers(5000000, 8999999)}",
                        f"0812{rng.integers(10000000, 99999999)}", f"(021) {rng.integers(5000000, 8999999)}"]),
            email=f"finance@{name.split()[1].lower()}{name.split()[2].lower() if len(name.split()) > 2 else ''}.co.id",
            company=pick(["NKM", "NKL"], p=[0.7, 0.3]), status="Active",
            last_posting=str(pd.Timestamp("2025-12-31") - pd.Timedelta(days=int(rng.integers(0, 400))))[:10],
            created_on=str(pd.Timestamp("2012-01-01") + pd.Timedelta(days=int(rng.integers(0, 4700))))[:10],
        ))
    return pd.DataFrame(rows), pd.DataFrame(truth)


def corrupt_vendors(v, tag=""):
    v = v.copy()
    n = len(v)
    for i in v.index:
        r = v.loc[i]
        key = r.vendor_code
        u = rng.random(12)
        if r.country != "SG" and r.country not in ("CN", "JP", "DE"):
            if u[0] < 0.05:
                v.at[i, "npwp"] = ""; flag("Supplier", key, "Missing tax number (NPWP)")
            elif u[0] < 0.065:
                v.at[i, "npwp"] = r.npwp.replace(".", "")[:-3]; flag("Supplier", key, "Invalid tax number length")
        if u[1] < 0.04:
            v.at[i, "bank_account"] = ""; flag("Supplier", key, "Missing bank account")
        elif u[1] < 0.12:
            a = r.bank_account; v.at[i, "bank_account"] = f"{a[:3]}-{a[3:6]}-{a[6:]}"; flag("Supplier", key, "Bank account with separators")
        if u[2] < 0.04:
            v.at[i, "postal_code"] = ""; flag("Supplier", key, "Missing postal code")
        elif u[2] < 0.10:
            v.at[i, "postal_code"] = r.postal_code + ".0"; flag("Supplier", key, "Postal code stored as number")
        if u[3] < 0.08:
            v.at[i, "vendor_name"] = "  " + r.vendor_name.upper() + " "; flag("Supplier", key, "Name casing / whitespace")
        if u[4] < 0.05:
            v.at[i, "payment_terms"] = ""; flag("Supplier", key, "Missing payment terms")
        if u[5] < 0.03:
            v.at[i, "email"] = r.email.replace("@", "@@").replace(".co.id", ""); flag("Supplier", key, "Invalid email")
        if u[6] < 0.10 and r.status == "Active":                # obsolete vendor: inactive, nothing posted for 2+ years
            v.at[i, "status"] = "Inactive"
            v.at[i, "last_posting"] = str(pd.Timestamp("2023-06-30") - pd.Timedelta(days=int(rng.integers(0, 900))))[:10]
            flag("Supplier", key, "Obsolete (out of scope unless open items)")
    return v


def duplicates(v, share=0.08, start=90000):
    """Create duplicate records of existing vendors, typed again under a new code."""
    src = v[v.status == "Active"].sample(frac=share, random_state=int(rng.integers(1e6)))
    dups = []
    for k, (_, r) in enumerate(src.iterrows()):
        d = r.copy()
        d["vendor_code"] = f"V{start + k:05d}"
        style = rng.integers(4)
        core = r.vendor_name.strip().split(" ", 1)[1] if r.vendor_name.strip().split(" ", 1)[0] in ("PT", "CV") else r.vendor_name
        legal = r.vendor_name.strip().split(" ", 1)[0]
        d["vendor_name"] = [f"{legal}. {core}", f"{core.upper()}, {legal}", core, f"{legal} {core} "][style]
        if rng.random() < 0.35:
            d["npwp"] = ""                                   # duplicate typed without tax number: only fuzzy matching finds it
        elif rng.random() < 0.5 and r.npwp:
            n = "".join(ch for ch in r.npwp if ch.isdigit())[-15:]
            d["npwp"] = n
        d["created_on"] = str(pd.Timestamp("2019-01-01") + pd.Timedelta(days=int(rng.integers(0, 2000))))[:10]
        d["bank_name"] = r.bank_name
        dups.append(d)
        flag("Supplier", d["vendor_code"], f"Duplicate of {r.vendor_code}")
    return pd.DataFrame(dups)


vend_raw, vend_truth = make_vendors(1320, 10001)
vend = corrupt_vendors(vend_raw)
vdup = duplicates(vend)
vendors = pd.concat([vend, vdup]).sample(frac=1, random_state=3).reset_index(drop=True)
vendors.to_csv(D / "legacy/vendors.csv", index=False)

# ============================================================ AP open items
def amount_text(x, cur):
    if cur == "USD":
        s = f"{abs(x):,.2f}"
    else:
        style = rng.choice(4, p=[0.66, 0.08, 0.23, 0.03])
        if style == 0:
            s = f"{abs(x):,.2f}"
        elif style == 1:
            s = f"{abs(x):,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")     # Indonesian: 1.250.000,00
        elif style == 2:
            s = f"{abs(x):.0f}"
        else:
            s = "Rp " + f"{abs(x):,.0f}".replace(",", ".")
    return f"({s})" if x < 0 else s


def date_text(d, p=(0.55, 0.25, 0.12, 0.08)):
    style = rng.choice(4, p=list(p))
    return [d.strftime("%d/%m/%Y"), d.strftime("%Y-%m-%d"), d.strftime("%d-%b-%Y"), d.strftime("%Y.%m.%d")][style]


def make_ap(vendors_df, n, start, period_end="2025-12-31"):
    act = vendors_df[(vendors_df.status == "Active") | (rng.random(len(vendors_df)) < 0.25)]
    w = np.where(act.vendor_code.str.startswith("V9"), 0.6, 1.0)
    pick_idx = rng.choice(len(act), size=n, p=w / w.sum())
    rows = []
    end = pd.Timestamp(period_end)
    for k, j in enumerate(pick_idx):
        v = act.iloc[j]
        cur = "USD" if v.country in ("SG", "CN", "JP", "DE") or rng.random() < 0.03 else "IDR"
        amt = float(np.round(rng.lognormal(np.log(45_000_000), 1.1), -3)) if cur == "IDR" else float(np.round(rng.lognormal(np.log(9000), 1.0), 2))
        if rng.random() < 0.06:
            amt = -np.round(amt * rng.uniform(0.05, 0.4), -3 if cur == "IDR" else 2)          # credit memo
        doc = end - pd.Timedelta(days=int(rng.integers(0, 120)))
        rows.append(dict(company=v.company, doc_no=f"{19 if v.company == 'NKM' else 29}{start + k:07d}",
                         vendor_code=v.vendor_code, invoice_ref=f"INV/{doc.year}/{rng.integers(1000, 99999)}",
                         doc_date=date_text(doc), currency=cur if rng.random() > 0.04 else ("Rp" if cur == "IDR" else "US$"),
                         amount=amount_text(amt, cur), _amount_true=amt, _cur_true=cur,
                         text=pick(["Spare parts", "Raw material", "Freight", "Service", "Packaging material", "Consumables", "Tooling"])))
    ap = pd.DataFrame(rows)
    for i in ap.sample(frac=0.004, random_state=int(rng.integers(1e6))).index:      # rounding residues
        ap.at[i, "amount"] = "0.00"; ap.at[i, "_amount_true"] = 0.0
        flag("AP open item", ap.at[i, "doc_no"], "Zero amount")
    for i in ap.index:
        if "." in ap.at[i, "amount"] and "," in ap.at[i, "amount"] and ap.at[i, "amount"].rstrip(")").endswith(",00"):
            flag("AP open item", ap.at[i, "doc_no"], "Amount in Indonesian number format")
        if ap.at[i, "currency"] in ("Rp", "US$"):
            flag("AP open item", ap.at[i, "doc_no"], "Non-standard currency code")
    dup = ap.sample(frac=0.006, random_state=int(rng.integers(1e6)))                 # extract duplicated some lines
    for _, r in dup.iterrows():
        flag("AP open item", r.doc_no, "Duplicate line in extract")
    return pd.concat([ap, dup]).sample(frac=1, random_state=5).reset_index(drop=True)


ap = make_ap(vendors, 6200, 1)
truth_ap = ap.drop_duplicates("doc_no")[["company", "doc_no", "_cur_true", "_amount_true"]]
truth_ap.to_csv(D / "_answer_key/ap_true_amounts.csv", index=False)
ap.drop(columns=["_amount_true", "_cur_true"]).to_csv(D / "legacy/ap_open_items.csv", index=False)

# ============================================================ employees
FIRST_M = ["Budi", "Agus", "Andi", "Dedi", "Eko", "Fajar", "Hendra", "Irfan", "Joko", "Rizky", "Wahyu", "Yusuf", "Arif", "Bayu", "Dimas", "Rudi", "Teguh", "Ahmad"]
FIRST_F = ["Siti", "Dewi", "Rina", "Ayu", "Fitri", "Indah", "Lestari", "Maya", "Nur", "Putri", "Ratna", "Sari", "Wulan", "Yuni", "Diah", "Novi"]
LAST = ["Santoso", "Wijaya", "Saputra", "Hidayat", "Pratama", "Kurniawan", "Setiawan", "Nugroho", "Wibowo", "Susanto", "Hakim",
        "Lubis", "Siregar", "Rahmawati", "Kusuma", "Permana", "Halim", "Gunawan", "Simanjuntak", "Utami"]
GENDER = {"M": ["M", "Male", "L", "Laki-laki", "MALE", "m"], "F": ["F", "Female", "P", "Perempuan", "W"]}
PTKP = {"TK/0": ["TK/0", "TK-0", "TK0"], "TK/1": ["TK/1", "TK-1", "TK1"], "K/0": ["K/0", "K-0", "K0"], "K/1": ["K/1", "K-1", "K1"],
        "K/2": ["K/2", "K-2", "K2"], "K/3": ["K/3", "K-3", "K3"]}
HR_DATES = (0.70, 0.20, 0.06, 0.04)
POS = ["Operator", "Senior Operator", "Technician", "Supervisor", "Staff", "Senior Staff", "Officer", "Assistant Manager", "Manager"]


def make_emps(n, start, hire_lo="2008-01-01", hire_hi="2025-11-30"):
    rows = []
    for k in range(n):
        sex = "M" if rng.random() < 0.68 else "F"
        name = f"{pick(FIRST_M if sex == 'M' else FIRST_F)} {pick(LAST)}"
        dob = pd.Timestamp("1966-01-01") + pd.Timedelta(days=int(rng.integers(0, 365 * 38)))
        lo = max(pd.Timestamp(hire_lo), dob + pd.DateOffset(years=19))
        hire = lo + pd.Timedelta(days=int(rng.integers(0, max(30, (pd.Timestamp(hire_hi) - lo).days))))
        cc = COST_CENTRES[rng.choice(len(COST_CENTRES), p=[.18, .16, .07, .1, .04, .05, .03, .03, .14, .1, .05, .05])]
        status = "Active"
        term = ""
        u = rng.random()
        if u < 0.07:
            status = pick(["Terminated", "Resigned"]); term = str(pd.Timestamp("2025-01-01") + pd.Timedelta(days=int(rng.integers(0, 360))))[:10]
        elif u < 0.17:
            status = pick(["Terminated", "Resigned"]); term = str(pd.Timestamp("2018-01-01") + pd.Timedelta(days=int(rng.integers(0, 2500))))[:10]
        nik = "3" + "".join(str(x) for x in rng.integers(0, 10, 15))
        ptkp = pick(list(PTKP), p=[.3, .05, .12, .2, .2, .13])
        bank = BANKS[rng.choice(7, p=[0.4, 0.25, 0.15, 0.12, 0.03, 0.03, 0.02])]
        rows.append(dict(emp_no=f"{start + k:06d}", full_name=name, gender=wpick(GENDER[sex], 0.4), birth_date=date_text(dob, HR_DATES),
                         hire_date=date_text(hire, HR_DATES), status=status, termination_date=term, department=pick(cc[3]),
                         position=pick(POS), nik_ktp=nik, npwp=fmt_npwp(npwp15()) if rng.random() < 0.85 else "",
                         tax_status=wpick(PTKP[ptkp], 0.3), bank_name=wpick(bank[3], 0.55), bank_account=str(rng.integers(10**9, 10**10)),
                         email=f"{name.split()[0].lower()}.{name.split()[1].lower()}{rng.integers(1, 99)}@nkgroup.co.id",
                         mobile=pick([f"0812{rng.integers(10000000, 99999999)}", f"+62813{rng.integers(10000000, 99999999)}", f"0857-{rng.integers(1000, 9999)}-{rng.integers(1000, 9999)}"])))
    return pd.DataFrame(rows)


def corrupt_emps(e):
    e = e.copy()
    for i in e.index:
        key = e.at[i, "emp_no"]
        u = rng.random(8)
        if u[0] < 0.04:
            e.at[i, "nik_ktp"] = ""; flag("Employee", key, "Missing NIK")
        elif u[0] < 0.07:
            e.at[i, "nik_ktp"] = e.at[i, "nik_ktp"][:15]; flag("Employee", key, "Invalid NIK length")
        if u[1] < 0.06:
            old = pick(list(RENAMED)); e.at[i, "department"] = old; flag("Employee", key, "Department renamed (old name)")
        if u[2] < 0.012:
            e.at[i, "birth_date"] = e.at[i, "hire_date"]; flag("Employee", key, "Birth date equals hire date")
        if u[3] < 0.03:
            e.at[i, "bank_account"] = ""; flag("Employee", key, "Missing bank account")
        if u[4] < 0.06:
            e.at[i, "full_name"] = e.at[i, "full_name"].upper() + "  "; flag("Employee", key, "Name casing / whitespace")
        if e.at[i, "status"] != "Active" and e.at[i, "termination_date"] < "2025-01-01":
            flag("Employee", key, "Terminated before 2025 (out of scope)")
    return e


emps = corrupt_emps(make_emps(1180, 100001))
# rehires: same person (same NIK) re-entered with a new number
rh = emps[(emps.status != "Active") & (emps.nik_ktp.str.len() == 16)].sample(n=22, random_state=8).copy()
for k, i in enumerate(rh.index):
    old = rh.loc[i, "emp_no"]
    rh.at[i, "emp_no"] = f"{120001 + k:06d}"; rh.at[i, "status"] = "Active"; rh.at[i, "termination_date"] = ""
    rh.at[i, "hire_date"] = date_text(pd.Timestamp("2024-03-01") + pd.Timedelta(days=int(rng.integers(0, 500))), HR_DATES)
    flag("Employee", old, f"Rehired as {rh.at[i, 'emp_no']} (same NIK)")
emps = pd.concat([emps, rh]).sample(frac=1, random_state=9).reset_index(drop=True)
emps.to_csv(D / "legacy/employees.csv", index=False)

# ============================================================ delta between mock 1 and mock 2 extracts
dv_raw, _ = make_vendors(36, 20001)
dv = corrupt_vendors(dv_raw)
dv.to_csv(D / "legacy_delta/vendors.csv", index=False)
dap = make_ap(pd.concat([vendors, dv]), 420, 7001)
dap.drop(columns=["_amount_true", "_cur_true"]).to_csv(D / "legacy_delta/ap_open_items.csv", index=False)
all_true = pd.concat([truth_ap, dap.drop_duplicates("doc_no")[["company", "doc_no", "_cur_true", "_amount_true"]]])
all_true.to_csv(D / "_answer_key/ap_true_amounts.csv", index=False)


def aging(t):   # the legacy AP aging report finance hands over with each extract (control totals)
    return (t.assign(company_code=t.company.map({k: v[0] for k, v in COMPANY.items()}))
             .groupby(["company_code", "_cur_true"]).agg(open_items=("doc_no", "count"), total_amount=("_amount_true", "sum"))
             .reset_index().rename(columns={"_cur_true": "currency"}).round(2))


aging(truth_ap).to_csv(D / "legacy/ap_aging_report.csv", index=False)
aging(all_true).to_csv(D / "legacy_delta/ap_aging_report.csv", index=False)
de = corrupt_emps(make_emps(14, 125001, hire_lo="2025-12-01", hire_hi="2025-12-31"))
de.to_csv(D / "legacy_delta/employees.csv", index=False)

# ============================================================ business corrections after mock 1
# data owners chase missing tax numbers, bank accounts and NIKs; most come back, some do not
corr = []
allv = vendors                      # delta records did not exist when the corrections were requested
truth_map = dict(zip(vend_truth.vendor, vend_truth.npwp))
for _, r in allv.iterrows():
    if r.npwp == "" and r.country not in ("SG", "CN", "JP", "DE") and not r.vendor_code.startswith("V9") and rng.random() < 0.9:
        n = truth_map.get(r.vendor_code) or npwp15()
        corr.append(dict(object="Supplier", legacy_key=r.vendor_code, field="npwp", corrected_value="0" + n, source="Tax team"))
    if r.bank_account == "" and rng.random() < 0.88:
        corr.append(dict(object="Supplier", legacy_key=r.vendor_code, field="bank_account", corrected_value=str(rng.integers(10**9, 10**10)), source="AP team"))
    if r.postal_code == "" and rng.random() < 0.9:
        pre = [c[1] for c in CITIES if c[0] == r.city]
        corr.append(dict(object="Supplier", legacy_key=r.vendor_code, field="postal_code", corrected_value=(pre[0] if pre else "101") + str(rng.integers(10, 99)), source="Procurement"))
for _, r in emps.iterrows():
    if (r.nik_ktp == "" or len(r.nik_ktp) != 16) and rng.random() < 0.85:
        corr.append(dict(object="Employee", legacy_key=r.emp_no, field="nik_ktp", corrected_value="3" + "".join(str(x) for x in rng.integers(0, 10, 15)), source="HR"))
    if r.bank_account == "" and rng.random() < 0.8:
        corr.append(dict(object="Employee", legacy_key=r.emp_no, field="bank_account", corrected_value=str(rng.integers(10**9, 10**10)), source="Payroll"))
    if r.birth_date == r.hire_date and rng.random() < 0.9:
        corr.append(dict(object="Employee", legacy_key=r.emp_no, field="birth_date", corrected_value=str(pd.Timestamp("1975-01-01") + pd.Timedelta(days=int(rng.integers(0, 365 * 25))))[:10], source="HR"))
pd.DataFrame(corr).to_csv(D / "business_corrections.csv", index=False)
pd.DataFrame(issues).to_csv(D / "_answer_key/injected_issues.csv", index=False)

print(f"vendors {len(vendors):,} (+{len(dv)} delta, {len(vdup)} duplicates) | AP items {len(ap):,} (+{len(dap)}) | "
      f"employees {len(emps):,} (+{len(de)}) | corrections {len(corr)} | injected issues {len(issues):,}")
