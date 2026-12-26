"""Bounded, offline spreadsheet transformation. No network or telemetry."""
from __future__ import annotations

from collections import Counter
import csv
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
import hashlib
import hmac
import io
import json
import re
import secrets
from pathlib import Path, PurePosixPath
from zipfile import BadZipFile, ZipFile
from typing import Any, Iterable

MAX_FILE = 20 * 1024 * 1024
MAX_EXPANDED = 100 * 1024 * 1024
MAX_ENTRY = 25 * 1024 * 1024
MAX_CELLS = 250_000
MAX_COLS = 2048
MAX_SHEETS = 100
MAX_ENTRIES = 1500

class ShieldError(ValueError):
    """Invalid input or refused operation. Errors never include cell values."""

# Order matters: GSTIN before PAN, IBAN and card before phone candidates.
PATTERNS = [
    ("GSTIN", r"(?<![A-Z0-9])[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][A-Z0-9]Z[A-Z0-9](?![A-Z0-9])"),
    ("PAN", r"(?<![A-Z0-9])[A-Z]{5}[0-9]{4}[A-Z](?![A-Z0-9])"),
    ("TAN", r"(?<![A-Z0-9])[A-Z]{4}[0-9]{5}[A-Z](?![A-Z0-9])"),
    ("EMAIL", r"[A-Z0-9._%+\-]+@[A-Z0-9.-]+\.[A-Z]{2,}"),
    ("AADHAAR_CANDIDATE", r"(?<!\d)[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}(?!\d)"),
    ("IBAN_CANDIDATE", r"(?<![A-Z0-9])[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]){11,30}(?![A-Z0-9])"),
    ("SSN_CANDIDATE", r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)"),
    ("PHONE_CANDIDATE", r"(?<![\w\d])(?:\+\d{1,3}[ .-]?)?(?:\(?\d{2,4}\)?[ .-]?)?\d{3,5}[ .-]?\d{4,5}(?![\w\d])"),
]
COMBINED = re.compile("|".join("(?P<" + name + ">" + pattern + ")" for name, pattern in PATTERNS), re.I)
HEADER_RULES = {
    "PAN": {"pan", "pan number", "pan no", "permanent account number"},
    "TAN": {"tan", "tan number", "tan no", "tax deduction account number"},
    "TAX_IDENTIFIER": {"tan pan", "pan tan", "tax registration id", "taxpayer id"},
    "GSTIN": {"gstin", "gst no", "gst number", "gst registration number", "tax id", "tin", "vat id", "gstin number", "gstin no"},
    "AADHAAR": {"aadhaar", "aadhar", "aadhaar number", "aadhar number", "aadhaar no", "aadhar no", "uid", "uidai"},
    "NAME": {"name", "full name", "first name", "last name", "employee name", "customer name", "client name", "vendor name", "beneficiary name", "account holder", "account holder name", "deductor", "deductee", "assessee", "taxpayer name", "legal name", "trade name", "company name", "entity name", "business name", "name of deductor", "name of deductee"},
    "BANK_ACCOUNT": {"account number", "account no", "bank account", "bank account number", "iban", "account #", "bank a c", "bank ac", "bank acct", "bank acct number"},
    "CONTACT": {"email", "email address", "e mail", "phone", "phone number", "mobile", "mobile number", "contact number", "telephone", "phone no", "mobile no", "contact no", "telephone number", "phone number", "phone no number"},
    "ADDRESS": {"address", "street address", "home address", "residential address", "postal address", "billing address", "shipping address"},
    "IDENTIFIER": {"passport", "passport number", "ssn", "social security number", "national id", "national insurance number", "employee id", "customer id", "client id", "date of birth", "birth date", "birthdate", "dob", "credit card", "card number", "upi id", "vpa", "client code", "customer code", "employee code", "vendor code", "beneficiary id", "investor id", "investor code", "user id", "user code", "account id", "subscriber id", "member id", "folio number", "folio no", "broker client code", "demat account number", "dp id", "dpid"},
    "SECRET": {"api key", "access token", "password", "secret", "private key", "bearer token", "refresh token", "pin", "otp", "cvv", "security code", "login password", "transaction password"},
    # Explicit labels are essential for jurisdictions/registrations with variable formats.
    "FOREIGN_TAX_ID": {"ftin", "foreign tin", "foreign tax id", "foreign taxpayer identification number", "foreign tax identification number", "foreign tax number", "foreign tax identification no", "taxpayer identification number", "taxpayer number", "tax number", "national tax number", "national tax id", "tax registration number"},
    "PT": {"pt", "pt number", "professional tax", "professional tax number", "professional tax registration number", "professional tax enrolment number", "professional tax enrollment number", "ptrc", "ptec", "ptrc number", "ptec number"},
    "ESI": {"esi", "esi number", "esic", "esic number", "esic insurance number", "esi insurance number", "employees state insurance number", "employer esi code", "esic employer code", "esi employer code", "esi ip number", "ip number"},
    "PF": {"pf", "pf number", "pf account", "pf account number", "pf member id", "provident fund number", "provident fund account number", "epf", "epf number", "epfo number", "epfo member id", "epf member id", "epf account number", "member pf number", "pf establishment code"},
    "UAN": {"uan", "uan number", "universal account number", "universal account no"},
    "CIN": {"cin", "cin number", "corporate identification number", "corporate identity number", "company registration number", "company identification number"},
    "LLPIN": {"llpin", "llpin number", "llp registration number", "limited liability partnership identification number"},
    "DIN": {"din", "din number", "director identification number", "dpin", "designated partner identification number"},
    "BANK_ROUTING": {"ifsc", "ifsc code", "swift", "swift code", "bic", "bic code", "swift bic", "swift bic code", "bank routing number", "routing number", "aba routing number", "sort code", "bsb", "bsb code", "transit number", "bank branch code", "micr", "micr code"},
    "VAT_ID": {"vat number", "vat registration number", "vat id", "vat identification number", "eu vat number", "eu vat id", "vat tax number"},
    "EIN": {"ein", "ein number", "employer identification number", "employer tax id", "us ein", "federal tax id"},
    "US_TAX_ID": {"ssn", "us ssn", "social security number", "itin", "itin number", "individual taxpayer identification number"},
    "UK_TAX_ID": {"utr", "uk utr", "unique taxpayer reference", "national insurance number", "ni number", "nino", "uk nino", "uk national insurance number"},
    "CANADA_ID": {"sin", "canada sin", "social insurance number", "canadian business number", "canada business number"},
    "AU_TAX_ID": {"tfn", "australian tfn", "tax file number", "abn", "australian business number", "acn", "australian company number"},
    "EU_TAX_ID": {"steuer id", "german tax id", "german steuer id", "steueridentifikationsnummer", "siren", "siret", "french tax number", "numero fiscal", "spi number", "fiscal code", "codice fiscale", "nif", "nie", "tax identification code", "personal identity code", "personal tax number"},
    "ASIA_TAX_ID": {"trn", "uae trn", "tax registration no", "uen", "singapore uen", "nric", "fin", "nric fin", "singapore nric", "singapore fin", "my number", "japan my number", "individual number", "china tin", "chinese tax id", "hong kong tax number", "hkid", "taxpayer reference number"},
    "OTHER_TAX_ID": {"cpf", "cnpj", "rfc", "curp", "brazil cpf", "brazil cnpj", "mexico rfc", "mexico curp", "south africa tax number", "south african tax number", "tax reference number", "ird number", "new zealand ird"},
    "PERSONAL_ATTRIBUTE": {"gender", "sex", "age", "marital status", "nationality", "citizenship", "place of birth", "country of birth", "mother name", "father name", "spouse name", "emergency contact name", "religion", "ethnicity", "blood group", "health information", "medical information", "disability", "personal details", "family details"},
    "IDENTITY_DOCUMENT": {"passport no", "passport id", "passport no number", "driving licence", "driving license", "driving licence number", "driving license number", "driver license number", "driver licence number", "voter id", "voter id number", "epic number", "ration card number", "residence permit", "residence permit number", "visa number", "national identity number", "national identity card number", "identification number"},
    "CONTACT_EXTRA": {"personal email", "work email", "business email", "alternate email", "alternate email address", "personal mobile", "alternate mobile", "alternate mobile number", "office phone", "home phone", "landline", "landline number", "whatsapp", "whatsapp number", "emergency contact", "emergency contact number", "contact person", "fax", "fax number"},
    "ADDRESS_EXTRA": {"registered address", "registered office address", "permanent address", "current address", "present address", "correspondence address", "mailing address", "office address", "work address", "residence address", "flat number", "house number", "street", "street name", "locality", "pin code", "pincode", "postal code", "zip code", "postcode", "residential pin code"},
    "OTHER_ACCOUNT_ID": {"bank account no", "account no number", "account holder id", "customer reference", "client reference", "customer reference number", "client reference number", "dp client id", "depository participant id", "demat id", "trading account", "trading account id", "trading account number", "upi", "upi handle", "upi address", "card no", "credit card number", "debit card number", "wallet address", "wallet id", "crypto wallet address", "policy number", "insurance policy number", "medical record number", "patient id", "hospital number", "student id", "registration id"},
}

def normalize(value: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value.casefold()).split())

def category(value: Any, extra: set[str]) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = normalize(value)
    if normalized in extra:
        return "CUSTOM_COLUMN"
    for kind, aliases in HEADER_RULES.items():
        if normalized in {normalize(term) for term in aliases}:
            return kind
    roles = r"(?:deductor|deductee|assessee|taxpayer|client|customer|employee|vendor|supplier|beneficiary|investor|payer|payee|account holder|person|company|entity|business|proprietor|partner)"
    if re.fullmatch(rf"(?:name of (?:the )?{roles}|{roles} name)", normalized):
        return "NAME"
    if re.fullmatch(rf"{roles} (?:id|code|number|reference)", normalized):
        return "IDENTIFIER"
    return None

# Known headings aid structure recognition; they are not assurances that cell values are safe.
FINANCIAL_HEADERS = {
    "amount", "value", "gross receipts", "gross receipt", "gross amount", "net amount",
    "tds deducted", "tds", "tds category", "tds amount", "turnover", "section", "tax",
    "tax amount", "tax paid", "taxable amount", "taxable value", "balance", "debit", "credit",
    "profit", "loss", "income", "expense", "date", "period", "description", "particulars",
    "category", "status", "quantity", "rate", "price", "total", "remarks", "transaction date",
    "opening balance", "closing balance", "financial year", "assessment year", "month", "year",
    "department", "serial number", "sr no", "s no", "item", "product", "type", "scheme",
    "gross profit", "net profit", "gross turnover", "purchase value", "sale value", "charges",
    "revenue", "salary", "gross salary", "net salary", "tax withheld", "deduction", "deductions",
    "dividend", "interest", "tax rate", "financial amount", "assessable value",
    "currency", "units", "cost", "market value", "purchase price", "sale price"
}
SENSITIVE_WORDS = re.compile(r"\b(?:name|client|customer|deductor|deductee|employee|beneficiary|assessee|aadhaar|aadhar|pan|tan|gstin|passport|address|email|phone|mobile|contact|password|secret|identifier|account\s+(?:id|number|no)|bank\s+account|ftin|tin|esic|epfo|uan|ifsc|ssn|ein|itin|vat|nric|cpf|cnpj|rfc|curp|birth|gender|taxpayer|routing|wallet|licence|license)\b", re.I)
TOKEN_RE = re.compile(r"\[[A-Z_]+_[0-9a-f]{16}\]")
KEYVAL_RE = re.compile(r"^([^:=\n]{1,100})\s*[:=]\s*(.+)$", re.S)
# A common financial-report shape: entity name followed by a parenthesized PAN/TAN/GSTIN.
ENTITY_REF_RE = re.compile(r"^([^()\n]{2,120}?)\s*\(([^()\n]{1,180})\)\s*$")
TOTAL_LABELS = {"total", "grand total", "subtotal", "sub total"}
def _blank(value):
    return value is None or (isinstance(value,str) and value.strip() in {"", ":", "-", "—", "–", "|"})
def _heading(value):
    return isinstance(value,str) and normalize(value) in FINANCIAL_HEADERS
def _inline_kind(value, extra):
    if not isinstance(value,str):
        return None, None
    m=KEYVAL_RE.fullmatch(value.strip())
    if m:
        return category(m.group(1),extra),m
    return None,None
def _possible_unknown_label(value, extra):
    if not isinstance(value,str) or len(value)>100 or category(value,extra) or _heading(value):
        return False
    # Restrict to label-like text, not arbitrary narrative; still flag possible unknown identifiers.
    return bool(SENSITIVE_WORDS.search(value)) and not COMBINED.search(value)

def plan_layout(rows, session):
    """Plan recognized headings and metadata targets using values only; do not mutate source."""
    active = {}
    plans = []
    for index,row in enumerate(rows):
        present = [(i,v) for i,v in enumerate(row) if not _blank(v)]
        cats = {i:category(v, session.extra) for i,v in present if category(v,session.extra)}
        safe = {i for i,v in present if _heading(v)}
        # Existing table convention plus later/repeated recognizable table headings.
        # Recognized financial headings next to identifier labels indicate a table, not label/value metadata.
        has_raw_id = any(isinstance(v,str) and COMBINED.search(v) for _,v in present)
        alternating_pairs = (len(present) >= 4 and len(present)%2 == 0 and
            all(present[j][0] in cats or present[j][0] in safe for j in range(0,len(present),2)) and
            all(present[j+1][0] not in cats and present[j+1][0] not in safe for j in range(0,len(present),2)))
        # A first-row alternating sequence of only generic strings could instead be a
        # table heading with custom columns; keep the warning and avoid claiming a schema.
        if alternating_pairs and index==0 and not has_raw_id and all(isinstance(v,str) for _,v in present):
            session.audit.warnings["AMBIGUOUS_FIRST_ROW_LAYOUT_REVIEW"] += 1
        header = bool(cats) and bool(safe or len(cats)>=2) and not has_raw_id and not alternating_pairs
        # First-row layout still supports a single known column in a conventional table.
        if index == 0 and cats and not has_raw_id and not alternating_pairs and (len(present)>2 or len(present)==1):
            header = True
        if header:
            active = cats.copy()
            session.audit.warnings["TABLE_HEADER_ROWS_DETECTED"] += 1
            if len(present)==1:
                session.audit.warnings["SINGLE_COLUMN_LAYOUT_REVIEW"] += 1
            if len(present)>len(cats)+len(safe):
                session.audit.warnings["UNKNOWN_TABLE_HEADER_COLUMNS_REVIEW"] += len(present)-len(cats)-len(safe)
            plans.append(({}, set(cats)|safe))
            continue
        if cats:
            # Sparse horizontal metadata: pairs of recognized label and following non-label, non-heading value.
            # Empty or punctuation-only cells (including merged label extents) do not obstruct adjacency.
            targets = {}
            if len(present) >= 2 and (len(present) == 2 or alternating_pairs):
                for j in range(0,len(present)-1,2):
                    idx, val = present[j]
                    vi, vv = present[j+1]
                    if idx in cats and vi not in cats and vi not in safe:
                        targets[vi] = cats[idx]
                if targets:
                    active = {}
                    session.audit.warnings["METADATA_VALUE_CELLS_DETECTED"] += len(targets)
                    plans.append((targets,set(cats)|safe))
                    continue
            # A lone label may identify a vertical metadata field. Only claim a one-cell
            # next row in the same column; otherwise flag ambiguity for manual review.
            if len(present)==1 and index+1<len(rows):
                ci=present[0][0]
                nxt=[(i,v) for i,v in enumerate(rows[index+1]) if not _blank(v)]
                if len(nxt)==1 and nxt[0][0]==ci and not category(nxt[0][1],session.extra) and not _heading(nxt[0][1]):
                    active={}
                    session.audit.warnings["VERTICAL_METADATA_VALUE_CELLS_DETECTED"] += 1
                    plans.append(({},set(cats)))
                    # Record next row target externally at end of pass.
                    # A subsequent row with a genuine heading is excluded by checks above.
                    plans[-1] = ({},set(cats),ci,cats[ci])
                    continue
            session.audit.warnings["AMBIGUOUS_SENSITIVE_LABEL_ROWS_REVIEW"] += 1
            # Do not guess associations to ordinary amounts on ambiguous rows.
            plans.append(({},set(cats)|safe))
            continue

        # Reset column associations on a recognized unrelated header row. Stop at a total line.
        if len(safe)>=2 and not has_raw_id:
            active={}
            plans.append(({},safe))
            continue
        if any(isinstance(v,str) and normalize(v) in TOTAL_LABELS for _,v in present):
            active={}
            plans.append(({},set(i for i,v in present if isinstance(v,str) and normalize(v) in TOTAL_LABELS)))
            continue
        if not present:
            if active and all(v is None or v=="" for v in row):
                session.audit.warnings["TABLE_GAP_REVIEW"] += 1
            plans.append(({},set()))
            continue
        kinds = {i:k for i,k in active.items() if i < len(row)}
        plans.append((kinds,set()))
    for i,p in enumerate(plans[:-1]):
        if len(p)==4:
            ci,k=p[2:]
            plans[i]=(p[0],p[1])
            plan=plans[i+1]
            plans[i+1]=({**plan[0],ci:k},plan[1])
    return [(p[0],p[1]) for p in plans]

@dataclass
class Audit:
    report_version: int = 2
    input_type: str = ""
    row_count: int = 0
    cell_count: int = 0
    sheets_exported: int = 0
    counts: Counter[str] = field(default_factory=Counter)
    warnings: Counter[str] = field(default_factory=Counter)
    def as_dict(self) -> dict:
        return {
            "report_version": self.report_version, "input_type": self.input_type,
            "rows_included": self.row_count, "cells_examined": self.cell_count,
            "sheets_included": self.sheets_exported,
            "findings": dict(sorted(self.counts.items())),
            "warnings": dict(sorted(self.warnings.items())),
            "review_required": True,
            "limitation": "Pattern and header rules are incomplete; inspect the output before sharing. This is not anonymization certification.",
        }

@dataclass
class Session:
    audit: Audit
    extra: set[str]
    key: bytes = field(default_factory=lambda: secrets.token_bytes(32))
    def token(self, value: Any, kind: str) -> str:
        self.audit.counts[kind] += 1
        # No key or plaintext mapping is written to disk. Tokens are per run.
        raw = str(value)
        if kind in {"CONTACT", "EMAIL", "NAME"}:
            raw = raw.strip().casefold()
        elif kind in {"PAN", "TAN", "GSTIN"}:
            raw = raw.strip().upper()
        digest = hmac.new(self.key, (kind + "\0" + raw).encode("utf-8"), hashlib.sha256).hexdigest()[:16]
        return f"[{kind}_{digest}]"
    def sanitize(self, value: Any, kind: str | None = None, *, formula: bool = False) -> Any:
        self.audit.cell_count += 1
        if self.audit.cell_count > MAX_CELLS:
            raise ShieldError("File exceeds supported cell limit.")
        if formula:
            self.audit.counts["FORMULA_REMOVED"] += 1
            return None
        if value is None or value == "":
            return value
        if kind:
            if kind == "TAX_IDENTIFIER" and isinstance(value,str):
                match=COMBINED.fullmatch(value.strip())
                if match and match.lastgroup in {"PAN","TAN","GSTIN"}:
                    return self.token(value,match.lastgroup)
            return self.token(value, kind)
        if isinstance(value, (date, datetime, time, timedelta, int, float, bool)):
            # Bare numeric IDs can remain; require header/custom rules for these.
            if isinstance(value, int) and not isinstance(value, bool):
                raw = str(value)
                if len(raw) == 12 and raw[0] in "23456789":
                    return self.token(raw, "AADHAAR_CANDIDATE")
            return value
        if not isinstance(value, str):
            self.audit.warnings["UNSUPPORTED_CELL_OMITTED"] += 1
            return None
        inline, label_match = _inline_kind(value,self.extra)
        if inline and label_match:
            raw=label_match.group(2)
            if inline=="TAX_IDENTIFIER":
                m=COMBINED.fullmatch(raw.strip())
                if m and m.lastgroup in {"PAN","TAN","GSTIN"}:
                    inline=m.lastgroup
            self.audit.warnings["INLINE_LABEL_VALUES_DETECTED"] += 1
            return label_match.group(1).strip() + ": " + self.token(raw,inline)
        compound=ENTITY_REF_RE.fullmatch(value)
        if compound and any(m.lastgroup in {"PAN","TAN","GSTIN"} for m in COMBINED.finditer(compound.group(2))):
            # Keep financial data in other cells; protect the entire name/reference field.
            name=self.token(compound.group(1),"NAME")
            inner=COMBINED.sub(lambda m: self.token(m.group(),m.lastgroup or "IDENTIFIER"),compound.group(2))
            self.audit.warnings["ENTITY_REFERENCE_CONTEXT_REVIEW"] += 1
            value=name+" ("+inner+")"
        else:
            value = COMBINED.sub(lambda m: self.token(m.group(), m.lastgroup or "IDENTIFIER"), value)
        # Flatten CSV/Excel spreadsheet expressions; even leading whitespace is unsafe.
        if value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@")):
            self.audit.counts["FORMULA_LIKE_TEXT_NEUTRALIZED"] += 1
            value = "'" + value
        return value

def _file_check(path: Path) -> str:
    if not path.is_file():
        raise ShieldError("Input must be an existing file.")
    if path.stat().st_size > MAX_FILE:
        raise ShieldError("Input exceeds the 20 MiB file limit.")
    suffix = path.suffix.lower()
    if suffix not in (".xlsx", ".csv"):
        raise ShieldError("Supported file types: UTF-8 CSV and XLSX only.")
    return suffix

def _preflight_xlsx(path: Path, audit: Audit) -> None:
    try:
        with ZipFile(path) as archive:
            infos = archive.infolist()
            if len(infos) > MAX_ENTRIES or sum(i.file_size for i in infos) > MAX_EXPANDED:
                raise ShieldError("Workbook archive exceeds the extraction limit.")
            if len({i.filename for i in infos}) != len(infos):
                raise ShieldError("Duplicate archive entries are not supported.")
            for info in infos:
                name = info.filename
                if info.flag_bits & 1 or info.file_size > MAX_ENTRY:
                    raise ShieldError("Encrypted or oversized workbook entry.")
                if name.startswith("/") or ".." in PurePosixPath(name).parts or "\\" in name:
                    raise ShieldError("Unsafe workbook archive path.")
                if not info.is_dir() and name.casefold().endswith((".xml", ".rels")):
                    xml = archive.read(info)
                    # Refuse unusual encodings and DTD/entity declarations; no network parser input.
                    if b"\x00" in xml or b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper():
                        raise ShieldError("Unsupported workbook XML.")
                lowered = name.lower()
                for prefix, warning in (
                    ("xl/externallinks/", "EXTERNAL_LINK_PARTS_REMOVED"),
                    ("xl/embeddings/", "EMBEDDED_OBJECT_PARTS_REMOVED"),
                    ("xl/media/", "IMAGE_PARTS_REMOVED"),
                    ("xl/charts/", "CHART_PARTS_REMOVED"),
                    ("xl/pivot", "PIVOT_PARTS_REMOVED"),
                    ("xl/vbaproject", "MACRO_PARTS_REMOVED"),
                    ("xl/comments", "COMMENT_PARTS_REMOVED"),
                    ("xl/threadedcomments/", "COMMENT_PARTS_REMOVED"),
                    ("docprops/", "METADATA_PARTS_REMOVED"),
                ):
                    if lowered.startswith(prefix):
                        audit.warnings[warning] += 1
    except (BadZipFile, RuntimeError, OSError) as exc:
        raise ShieldError("Input cannot be read as a supported XLSX workbook.") from exc

def _review_cell(value, kind, header_cell, session):
    if value is None or _blank(value) or header_cell or kind:
        return
    if isinstance(value,str):
        inline,_ = _inline_kind(value,session.extra)
        if not inline and not COMBINED.search(value):
            session.audit.warnings["UNCLASSIFIED_TEXT_CELLS_REVIEW"] += 1
        if _possible_unknown_label(value,session.extra):
            session.audit.warnings["POSSIBLE_UNKNOWN_SENSITIVE_LABELS_REVIEW"] += 1
    elif isinstance(value,(int,float,date,datetime,time,timedelta)) and not isinstance(value,bool):
        session.audit.warnings["UNCLASSIFIED_NUMERIC_OR_DATE_CELLS_REVIEW"] += 1

def _transform_csv(path: Path, session: Session) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file, strict=True)
        try:
            header = next(reader)
        except StopIteration:
            raise ShieldError("Empty CSV.")
        if not header or len(header) > MAX_COLS:
            raise ShieldError("Unsupported CSV columns.")
        rows=[header]
        for row in reader:
            if len(row)!=len(header):
                raise ShieldError("CSV row width differs from header width.")
            if (len(rows)+1)*len(header)>MAX_CELLS:
                raise ShieldError("File exceeds supported cell limit.")
            rows.append(row)
    plans=plan_layout(rows,session)
    for i,(row,(kinds,labels)) in enumerate(zip(rows,plans)):
        vals=[]
        for c,value in enumerate(row):
            kind=kinds.get(c)
            _review_cell(value,kind,c in labels,session)
            vals.append(session.sanitize(value,kind))
        writer.writerow(vals)
        if i:
            session.audit.row_count+=1
    session.audit.sheets_exported=1
    return output.getvalue().encode("utf-8-sig")

def _transform_xlsx(path: Path, session: Session) -> bytes:
    from openpyxl import Workbook, load_workbook
    from openpyxl.utils import column_index_from_string
    audit = session.audit
    _preflight_xlsx(path, audit)
    source = load_workbook(path, read_only=False, data_only=False, keep_links=False)
    result = Workbook()
    result.remove(result.active)
    try:
        if len(source.sheetnames) > MAX_SHEETS:
            raise ShieldError("Workbook exceeds the supported sheet limit.")
        pending = 0
        for sheet in source.worksheets:
            if sheet.sheet_state != "visible":
                audit.warnings["HIDDEN_SHEET_OMITTED"] += 1
                continue
            max_row, max_col = sheet.max_row, sheet.max_column
            if max_col > MAX_COLS or pending + max_row * max_col > MAX_CELLS:
                raise ShieldError("Workbook exceeds the supported sheet dimensions.")
            pending += max_row * max_col
            # ColumnDimension can represent grouped ranges.
            hidden_cols = set()
            for dim in sheet.column_dimensions.values():
                if dim.hidden:
                    start = dim.min or column_index_from_string(dim.index)
                    end = dim.max or start
                    hidden_cols.update(range(start, min(end, max_col) + 1))
            cols = [i for i in range(1, max_col + 1) if i not in hidden_cols]
            audit.warnings["HIDDEN_COLUMNS_OMITTED"] += len(hidden_cols)
            dest = result.create_sheet(f"Sheet_{audit.sheets_exported + 1:02}")
            if sheet.row_dimensions[1].hidden:
                audit.warnings["HIDDEN_HEADER_OMITTED"] += 1
            included_rows=[]
            rows=[]
            for row in range(1,max_row+1):
                if sheet.row_dimensions[row].hidden:
                    audit.warnings["HIDDEN_ROWS_OMITTED"] += 1
                    continue
                included_rows.append(row)
                rows.append([sheet.cell(row,c).value for c in cols])
            plans=plan_layout(rows,session)
            for row,(kinds,labels) in zip(included_rows,plans):
                sanitized=[]
                for i,c in enumerate(cols):
                    cell=sheet.cell(row,c)
                    if cell.comment:
                        audit.warnings["CELL_COMMENT_REMOVED"] += 1
                    if cell.hyperlink:
                        audit.warnings["HYPERLINK_REMOVED"] += 1
                    kind=kinds.get(i)
                    if cell.data_type!="f":
                        _review_cell(cell.value,kind,i in labels,session)
                    sanitized.append(session.sanitize(cell.value,kind,formula=cell.data_type=="f"))
                dest.append(sanitized)
                if row != 1:
                    audit.row_count += 1
            audit.sheets_exported += 1
        if not audit.sheets_exported:
            raise ShieldError("No visible, supported worksheets.")
        audit.warnings["WORKBOOK_REBUILT_VALUES_ONLY"] += 1
        audit.warnings["SHEET_NAMES_REPLACED"] += audit.sheets_exported
        audit.warnings["REVIEW_ALL_OUTPUT_DATA"] += audit.sheets_exported
        # Generic document properties; never copy source author or metadata.
        result.properties.creator = "SheetShield"
        result.properties.lastModifiedBy = "SheetShield"
        buf = io.BytesIO()
        result.save(buf)
        return buf.getvalue()
    finally:
        source.close()
        result.close()

def _run(path: Path | str, extra_columns: Iterable[str]) -> tuple[bytes, Audit]:
    path = Path(path)
    suffix = _file_check(path)
    session = Session(Audit(input_type=suffix[1:]), {normalize(c) for c in extra_columns})
    try:
        if suffix == ".csv":
            data = _transform_csv(path, session)
        else:
            data = _transform_xlsx(path, session)
    except ShieldError:
        raise
    except Exception:
        # Parser exceptions can contain original data; do not expose their text.
        raise ShieldError("File could not be parsed safely.") from None
    return data, session.audit

def scan(path: Path | str, *, extra_columns: Iterable[str] = ()) -> dict:
    """Return findings without writing a copy. Reports contain counts only."""
    _, audit = _run(path, extra_columns)
    return audit.as_dict()

def sanitize(path: Path | str, output: Path | str, *, extra_columns: Iterable[str] = ()) -> dict:
    """Create a new masked file. Refuses overwriting the input or any existing file."""
    source, target = Path(path), Path(output)
    if source.resolve() == target.resolve() or target.exists():
        raise ShieldError("Choose a new output file; overwrite is refused.")
    if source.suffix.lower() != target.suffix.lower():
        raise ShieldError("Output file extension must match input.")
    data, audit = _run(source, extra_columns)
    try:
        with target.open("xb") as file:
            file.write(data)
    except FileExistsError as exc:
        raise ShieldError("Output already exists.") from exc
    return audit.as_dict()

def write_report(report: dict, path: Path | str) -> None:
    with Path(path).open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2)
        file.write("\n")
