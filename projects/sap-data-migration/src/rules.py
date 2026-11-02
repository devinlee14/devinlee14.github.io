"""
Mapping and transformation rules, in two versions.

  v1 = the rules as first written from the mapping workshops, used in mock 1
  v2 = the rules after mock 1 findings were fixed, used in mock 2 (and cutover)

Every rule has an ID that appears in the mapping workbook, the cleansing log and the issue register.
"""
import re
from difflib import SequenceMatcher
import numpy as np
import pandas as pd

CUTOFF = pd.Timestamp("2025-12-31")
FOREIGN = {"SG", "CN", "JP", "DE"}
VALID_COUNTRIES = {"ID"} | FOREIGN

# ------------------------------------------------------------------ value mappings
COUNTRY_V1 = {"INDONESIA": "ID", "ID": "ID", "SG": "SG", "CN": "CN", "JP": "JP", "DE": "DE"}
COUNTRY_V2 = {**COUNTRY_V1, "INDO": "ID", "IDN": "ID"}

BANK_V1 = {  # exact legacy spellings collected in the mapping workshop
    "BCA": "0140397", "bca": "0140397", "Bank Central Asia": "0140397", "PT Bank Central Asia Tbk": "0140397",
    "Mandiri": "0080017", "Bank Mandiri": "0080017", "BANK MANDIRI (PERSERO)": "0080017",
    "BNI": "0090010", "Bank BNI": "0090010", "Bank Negara Indonesia": "0090010",
    "BRI": "0020307", "Bank BRI": "0020307", "Bank Rakyat Indonesia": "0020307",
    "Danamon": "0110042", "CIMB Niaga": "0220026", "Permata": "0130000", "Bank Permata": "0130000",
    "DBS": "DBSSSGSG", "Bank of China": "BKCHCNBJ", "Mizuho": "MHCBJPJT", "Deutsche Bank": "DEUTDEFF",
}
BANK_V2_NORM = {  # normalised key (upper case, letters only) -> bank key
    "BCA": "0140397", "BANKCENTRALASIA": "0140397", "PTBANKCENTRALASIATBK": "0140397",
    "MANDIRI": "0080017", "BANKMANDIRI": "0080017", "BANKMANDIRIPERSERO": "0080017", "BKMANDIRI": "0080017",
    "BNI": "0090010", "BANKBNI": "0090010", "BANKNEGARAINDONESIA": "0090010",
    "BRI": "0020307", "BANKBRI": "0020307", "BANKRAKYATINDONESIA": "0020307",
    "DANAMON": "0110042", "BANKDANAMONINDONESIA": "0110042",
    "CIMBNIAGA": "0220026", "CIMB": "0220026", "BANKCIMBNIAGA": "0220026",
    "PERMATA": "0130000", "BANKPERMATA": "0130000", "PERMATABANK": "0130000",
    "DBS": "DBSSSGSG", "DBSBANKLTD": "DBSSSGSG", "BANKOFCHINA": "BKCHCNBJ", "BOC": "BKCHCNBJ",
    "MIZUHO": "MHCBJPJT", "MIZUHOBANK": "MHCBJPJT", "DEUTSCHEBANK": "DEUTDEFF", "DEUTSCHEBANKAG": "DEUTDEFF",
}
BANK_COUNTRY = {"DBSSSGSG": "SG", "BKCHCNBJ": "CN", "MHCBJPJT": "JP", "DEUTDEFF": "DE"}

TERMS_V1 = {"NET 30": "Z030", "30 Days": "Z030", "NET 14": "Z014", "14 days": "Z014", "NET 45": "Z045", "45 days": "Z045",
            "NET 60": "Z060", "60 days": "Z060", "NET 90": "Z090", "90 days": "Z090", "COD": "Z000", "0 days": "Z000",
            "30 hari": "Z030"}
TERMS_V2 = {**{k.upper(): v for k, v in TERMS_V1.items()}, "30 HARI": "Z030", "N30": "Z030", "30": "Z030",
            "14 HARI": "Z014", "60 HARI": "Z060", "CASH": "Z000"}
DEFAULT_TERMS = "Z030"            # business decision (issue SUP-06): blank terms -> standard 30 days

CURRENCY_V1 = {"IDR": "IDR", "USD": "USD"}
CURRENCY_V2 = {**CURRENCY_V1, "RP": "IDR", "US$": "USD"}

COMPANY = {"NKM": "ID10", "NKL": "ID20"}

GENDER_V1 = {"M": "M", "MALE": "M", "F": "F", "FEMALE": "F"}
GENDER_V2 = {**GENDER_V1, "L": "M", "LAKI-LAKI": "M", "P": "F", "PEREMPUAN": "F", "W": "F"}

PTKP_VALID = {"TK/0", "TK/1", "TK/2", "TK/3", "K/0", "K/1", "K/2", "K/3"}

DEPT_V1 = {
    "Production 1": "1010100", "Produksi 1": "1010100", "PROD LINE 1": "1010100",
    "Production 2": "1010200", "Produksi 2": "1010200", "PROD LINE 2": "1010200",
    "QC": "1020100", "Quality Control": "1020100", "Quality": "1020100",
    "Maintenance": "1030100", "Maint": "1030100", "Engineering Maintenance": "1030100",
    "Purchasing": "1040100", "Procurement": "1040100", "Pembelian": "1040100",
    "Finance": "1050100", "Accounting": "1050100", "FAT": "1050100", "Finance & Accounting": "1050100",
    "HR": "1060100", "HRD": "1060100", "Human Resources": "1060100", "Personalia": "1060100",
    "IT": "1070100", "MIS": "1070100", "Information Technology": "1070100",
    "Logistics": "2010100", "Warehouse": "2010100", "Gudang": "2010100", "Logistics & Warehouse": "2010100",
    "Transport": "2020100", "Fleet": "2020100", "Transportasi": "2020100",
    "Sales Admin": "2030100", "Sales Administration": "2030100", "Marketing Admin": "2030100",
    "GA": "2040100", "General Affair": "2040100", "General Affairs": "2040100", "Umum": "2040100",
}
DEPT_V2 = {**DEPT_V1, "PPIC": "1010100", "Warehouse Spareparts": "2010100", "Engineering": "1030100"}   # renamed in 2024


def cfg(version):
    v2 = version == "v2"
    return dict(version=version, country=COUNTRY_V2 if v2 else COUNTRY_V1, terms=TERMS_V2 if v2 else TERMS_V1,
                currency=CURRENCY_V2 if v2 else CURRENCY_V1, gender=GENDER_V2 if v2 else GENDER_V1,
                dept=DEPT_V2 if v2 else DEPT_V1, v2=v2)


# ------------------------------------------------------------------ helpers
def clean_ws(s):
    return re.sub(r"\s+", " ", str(s)).strip() if isinstance(s, str) else ""


def digits(s):
    return re.sub(r"\D", "", s) if isinstance(s, str) else ""


DATE_FMTS_V1 = ["%d/%m/%Y", "%Y-%m-%d", "%d-%b-%Y"]
DATE_FMTS_V2 = DATE_FMTS_V1 + ["%Y.%m.%d"]


def parse_date(s, v2):
    if not isinstance(s, str) or not s.strip():
        return pd.NaT
    for f in (DATE_FMTS_V2 if v2 else DATE_FMTS_V1):
        try:
            return pd.to_datetime(s.strip(), format=f)
        except ValueError:
            pass
    return pd.NaT


def parse_amount_v1(s):
    """As first written: strip everything except digits, dot and minus; anything unparseable becomes 0."""
    neg = s.strip().startswith("(")
    x = pd.to_numeric(re.sub(r"[^0-9.\-]", "", s), errors="coerce")
    x = 0.0 if pd.isna(x) else float(x)
    return -x if neg else x


def parse_amount_v2(s):
    """Locale-aware: the last of '.' or ',' is the decimal separator when both appear;
    dot groups of exactly three digits ('1.250.000') are thousands separators."""
    t = s.strip()
    neg = t.startswith("(") and t.endswith(")")
    t = re.sub(r"(?i)rp|us\$|[()\s]", "", t)
    if "," in t and "." in t:
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", "")
    elif "," in t:
        t = t.replace(",", "") if re.fullmatch(r"\d{1,3}(,\d{3})+", t) else t.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", t):
        t = t.replace(".", "")
    x = float(t)
    return -x if neg else x


def bank_key(name, v2):
    if not isinstance(name, str) or not name.strip():
        return ""
    if v2:
        return BANK_V2_NORM.get(re.sub(r"[^A-Z]", "", name.upper()), "")
    return BANK_V1.get(name.strip(), "")


def split_name(name, width=40):
    """S/4 name fields are 40 characters: split at a word boundary into Name 1 / Name 2."""
    if len(name) <= width:
        return name, ""
    cut = name.rfind(" ", 0, width + 1)
    cut = cut if cut > 0 else width
    return name[:cut].strip(), name[cut:].strip()[:width]


def legal_form_first(name):
    """'SINAR JAYA ABADI, PT' / 'PT. Sinar ...' -> 'PT Sinar Jaya Abadi'."""
    n = clean_ws(name).replace("PT.", "PT").replace("CV.", "CV")
    m = re.match(r"^(.*),\s*(PT|CV)$", n, flags=re.I)
    if m:
        n = f"{m.group(2).upper()} {m.group(1)}"
    words = n.split(" ")
    out = []
    for w in words:
        if w.upper() in ("PT", "CV", "GMBH", "LTD", "CO.,"):
            out.append(w.upper() if w.upper() in ("PT", "CV") else w)
        elif w.isupper() and len(w) > 3:
            out.append(w.capitalize())
        else:
            out.append(w)
    return " ".join(out)


def name_core(name):
    n = legal_form_first(name).upper()
    n = re.sub(r"^(PT|CV)\s+", "", n)
    return re.sub(r"[^A-Z0-9 ]", "", n).strip()


def phone_e164(p):
    d = digits(p)
    if d.startswith("62"):
        d = d[2:]
    elif d.startswith("0"):
        d = d[1:]
    return "+62" + d if d else ""


EMAIL_RE = re.compile(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$")


def similar(a, b):
    return SequenceMatcher(None, a, b).ratio()
