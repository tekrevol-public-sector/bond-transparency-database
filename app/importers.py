"""Excel / CSV template import for bond issues and use of proceeds.

LEAs download a fixed template, fill it in, and upload it. Every row is parsed
and checked before anything is saved; a file with any row error is rejected as
a whole, with row-level messages the submitter can act on.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from openpyxl import Workbook, load_workbook

PROCEEDS_COLUMNS = [
    "issue_date", "par_amount", "is_rate_increase",
    "project_name", "fasrg_fund", "fasrg_function", "fasrg_object", "amount", "description",
]
REQUIRED = {"issue_date", "par_amount", "fasrg_fund", "fasrg_function", "fasrg_object", "amount"}


@dataclass
class ProceedsRow:
    line: int
    issue_date: date
    par_amount: Decimal
    is_rate_increase: Decimal
    project_name: str
    fasrg_fund: str
    fasrg_function: str
    fasrg_object: str
    amount: Decimal
    description: str


@dataclass
class ImportResult:
    rows: list[ProceedsRow] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors and bool(self.rows)


def template_xlsx() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Proceeds"
    ws.append(PROCEEDS_COLUMNS)
    ws.append(["2025-02-01", "25000000", "0.0300", "New elementary school",
               "599", "81", "6629", "18000000", "Construction contract, phase 1"])
    notes = wb.create_sheet("Instructions")
    for line in [
        "One row per use of proceeds. Repeat issue_date and par_amount on each row of the same issue.",
        "Dates as YYYY-MM-DD. Amounts in dollars without commas. Rates per $100 of taxable value.",
        "fasrg_fund = 3 digits, fasrg_function = 2 digits, fasrg_object = 4 digits (FASRG coding).",
    ]:
        notes.append([line])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _read_rows(filename: str, content: bytes) -> list[dict[str, str]]:
    if filename.lower().endswith(".csv"):
        text = content.decode("utf-8-sig")
        return [dict(r) for r in csv.DictReader(io.StringIO(text))]
    if filename.lower().endswith((".xlsx", ".xlsm")):
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        ws = wb["Proceeds"] if "Proceeds" in wb.sheetnames else wb.worksheets[0]
        it = ws.iter_rows(values_only=True)
        header = [str(h).strip() if h is not None else "" for h in next(it)]
        rows = []
        for values in it:
            if values is None or all(v is None or str(v).strip() == "" for v in values):
                continue
            rows.append({h: ("" if v is None else v) for h, v in zip(header, values)})
        return rows
    raise ValueError("Upload an .xlsx or .csv file built from the template.")


def _as_date(v) -> date:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return date.fromisoformat(str(v).strip())


def _as_decimal(v) -> Decimal:
    return Decimal(str(v).strip().replace(",", ""))


def _code(v, width: int) -> str:
    s = str(v).strip()
    if s.endswith(".0"):
        s = s[:-2]
    return s.zfill(width) if s.isdigit() else s


def parse_proceeds(filename: str, content: bytes) -> ImportResult:
    result = ImportResult()
    try:
        raw = _read_rows(filename, content)
    except (ValueError, KeyError, StopIteration) as exc:
        result.errors.append(str(exc) or "The file could not be read.")
        return result

    if raw:
        missing = REQUIRED - set(raw[0].keys())
        if missing:
            result.errors.append(f"Missing columns: {', '.join(sorted(missing))}. Use the template.")
            return result

    for i, r in enumerate(raw, start=2):  # header is line 1
        try:
            row = ProceedsRow(
                line=i,
                issue_date=_as_date(r["issue_date"]),
                par_amount=_as_decimal(r["par_amount"]),
                is_rate_increase=_as_decimal(r.get("is_rate_increase") or "0"),
                project_name=str(r.get("project_name") or "").strip(),
                fasrg_fund=_code(r["fasrg_fund"], 3),
                fasrg_function=_code(r["fasrg_function"], 2),
                fasrg_object=_code(r["fasrg_object"], 4),
                amount=_as_decimal(r["amount"]),
                description=str(r.get("description") or "").strip(),
            )
        except (ValueError, InvalidOperation, KeyError) as exc:
            result.errors.append(f"Row {i}: {exc.__class__.__name__}: check dates and amounts.")
            continue
        if row.amount <= 0 or row.par_amount <= 0:
            result.errors.append(f"Row {i}: amounts must be greater than zero.")
            continue
        if not (len(row.fasrg_fund) == 3 and len(row.fasrg_function) == 2
                and len(row.fasrg_object) == 4 and (row.fasrg_fund + row.fasrg_function
                                                    + row.fasrg_object).isdigit()):
            result.errors.append(f"Row {i}: FASRG codes must be 3-digit fund, 2-digit function, 4-digit object.")
            continue
        result.rows.append(row)

    if not raw:
        result.errors.append("The file has no data rows.")
    return result
