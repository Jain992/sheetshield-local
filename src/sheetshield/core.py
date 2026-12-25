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
    ("EMAIL", r"[A-Z0-9._%+\-]+@[A-Z0-9.-]+\.[A-Z]{2,}"),
    ("AADHAAR_CANDIDATE", r"(?<!\d)[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}(?!\d)"),
    ("IBAN_CANDIDATE", r"(?<![A-Z0-9])[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]){11,30}(?![A-Z0-9])"),
    ("SSN_CANDIDATE", r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)"),
    ("PHONE_CANDIDATE", r"(?<![\w\d])(?:\+\d{1,3}[ .-]?)?(?:\(?\d{2,4}\)?[ .-]?)?\d{3,5}[ .-]?\d{4,5}(?![\w\d])"),
]
COMBINED = re.compile("|".join("(?P<" + name + ">" + pattern + ")" for name, pattern in PATTERNS), re.I)
HEADER_RULES = {
    "PAN": {"pan", "pan number", "pan no", "permanent account number"},
    "GSTIN": {"gstin", "gst no", "gst number", "gst registration number", "tax id", "tin", "vat id"},
    "AADHAAR": {"aadhaar", "aadhar", "aadhaar number", "aadhar number", "uid", "uidai"},
    "NAME": {"name", "full name", "first name", "last name", "employee name", "customer name", "client name", "vendor name", "beneficiary name", "account holder", "account holder name"},
    "BANK_ACCOUNT": {"account number", "account no", "bank account", "bank account number", "iban", "account #", "bank a c", "bank ac", "bank acct", "bank acct number"},
    "CONTACT": {"email", "email address", "e mail", "phone", "phone number", "mobile", "mobile number", "contact number", "telephone"},
    "ADDRESS": {"address", "street address", "home address", "residential address", "postal address", "billing address", "shipping address"},
    "IDENTIFIER": {"passport", "passport number", "ssn", "social security number", "national id", "national insurance number", "employee id", "customer id", "client id", "date of birth", "dob", "credit card", "card number", "upi id", "vpa"},
    "SECRET": {"api key", "access token", "password", "secret", "private key", "bearer token", "refresh token"},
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
    return None

@dataclass
class Audit:
    report_version: int = 1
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
        if kind == "CONTACT" or kind == "EMAIL":
            raw = raw.casefold()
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
        kinds = [category(value, session.extra) for value in header]
        writer.writerow([session.sanitize(value) for value in header])
        for row in reader:
            if len(row) != len(header):
                raise ShieldError("CSV row width differs from header width.")
            writer.writerow([session.sanitize(value, kind) for value, kind in zip(row, kinds)])
            session.audit.row_count += 1
    session.audit.sheets_exported = 1
    session.audit.warnings["FIRST_ROW_USED_AS_HEADER"] += 1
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
            kinds = [category(sheet.cell(1, c).value, session.extra) for c in cols]
            # Never use a hidden first row to silently classify just the visible data.
            if sheet.row_dimensions[1].hidden:
                audit.warnings["HIDDEN_HEADER_OMITTED"] += 1
            for row in range(1, max_row + 1):
                if sheet.row_dimensions[row].hidden:
                    audit.warnings["HIDDEN_ROWS_OMITTED"] += 1
                    continue
                sanitized = []
                for c, kind in zip(cols, kinds):
                    cell = sheet.cell(row, c)
                    if cell.comment:
                        audit.warnings["CELL_COMMENT_REMOVED"] += 1
                    if cell.hyperlink:
                        audit.warnings["HYPERLINK_REMOVED"] += 1
                    sanitized.append(session.sanitize(cell.value, kind if row != 1 else None, formula=cell.data_type == "f"))
                dest.append(sanitized)
                if row != 1:
                    audit.row_count += 1
            audit.sheets_exported += 1
        if not audit.sheets_exported:
            raise ShieldError("No visible, supported worksheets.")
        audit.warnings["WORKBOOK_REBUILT_VALUES_ONLY"] += 1
        audit.warnings["SHEET_NAMES_REPLACED"] += audit.sheets_exported
        audit.warnings["FIRST_ROW_USED_AS_HEADER"] += audit.sheets_exported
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
