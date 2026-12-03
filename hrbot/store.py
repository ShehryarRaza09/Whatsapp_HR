"""Storage: Google Sheets (production) or a local CSV file (testing).

Both stores share the same behaviour:
- the header row always has Name, Field, Supervisor, Registration Date;
- any new piece of information (e.g. "Joining Date") becomes a new column automatically;
- the same Name + Field is never added twice; new details update the existing row instead.
"""
import csv
import logging
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .fields import norm

logger = logging.getLogger(__name__)

BASE_COLUMNS = ["Name", "Field", "Supervisor", "Registration Date"]

# Spoken / AI key -> sheet column name
COLUMN_ALIASES = {
    "joining date": "Joining Date", "joining_date": "Joining Date", "join date": "Joining Date",
    "joining": "Joining Date", "date of joining": "Joining Date", "start date": "Joining Date",
    "salary": "Salary", "tankhwah": "Salary", "pay": "Salary",
    "commission": "Commission",
    "phone": "Phone", "phone number": "Phone", "mobile": "Phone", "contact": "Phone", "number": "Phone",
    "email": "Email", "e-mail": "Email",
    "registration date": "Registration Date", "registration_date": "Registration Date",
}


def canonical_column(key: str) -> str:
    k = re.sub(r"[_\s]+", " ", str(key)).strip()
    if norm(k) in COLUMN_ALIASES:
        return COLUMN_ALIASES[norm(k)]
    return k.title() if k.isascii() else k


class Store:
    """Shared logic. Subclasses implement the five low-level methods."""

    # --- low-level, implemented by subclasses ---
    def _values(self) -> List[List[str]]: ...
    def _set_header(self, col: int, name: str): ...
    def _append_row(self, values: List[str]): ...
    def _update_cell(self, row: int, col: int, value: str): ...
    def _delete_row(self, row: int): ...

    # --- shared ---
    def _ensure_base_columns(self):
        headers = self.headers()
        for col in BASE_COLUMNS:
            if not any(norm(h) == norm(col) for h in headers):
                self._set_header(len(headers) + 1, col)
                headers.append(col)

    def headers(self) -> List[str]:
        values = self._values()
        return [h.strip() for h in values[0]] if values else []

    def records(self) -> List[Dict[str, str]]:
        values = self._values()
        if not values:
            return []
        headers = [h.strip() for h in values[0]]
        out = []
        for row in values[1:]:
            if not any(str(c).strip() for c in row):
                continue
            row = list(row) + [""] * (len(headers) - len(row))
            out.append({h: str(v).strip() for h, v in zip(headers, row) if h})
        return out

    def _header_index(self, headers: List[str], name: str) -> Optional[int]:
        for i, h in enumerate(headers):
            if norm(h) == norm(name):
                return i
        return None

    def ensure_columns(self, names: List[str]) -> List[str]:
        """Create any missing columns. Returns the names that were created."""
        headers = self.headers()
        created = []
        for name in names:
            if self._header_index(headers, name) is None:
                self._set_header(len(headers) + 1, name)
                headers.append(name)
                created.append(name)
                logger.info("New column created: %s", name)
        return created

    def upsert(self, row: Dict[str, str]) -> Tuple[str, List[str]]:
        """Add a person, or update their existing row.

        row must have "Name". If "Field" is empty, only an existing person can be updated.
        Returns (status, created_columns); status is added | updated | duplicate | not_found | ambiguous.
        """
        row = {canonical_column(k): str(v).strip() for k, v in row.items() if v not in (None, "")}
        name, field = row.get("Name", ""), row.get("Field", "")
        data = self.records()
        matches = [
            i for i, r in enumerate(data)
            if norm(r.get("Name")) == norm(name) and (not field or norm(r.get("Field")) == norm(field))
        ]
        if not field and len(matches) != 1:
            return ("not_found" if not matches else "ambiguous"), []

        created = self.ensure_columns(list(row))
        headers = self.headers()

        if matches:
            existing = data[matches[0]]
            changes = {
                k: v for k, v in row.items()
                if k not in ("Name", "Field", "Supervisor", "Registration Date")
                and norm(existing.get(self._real_header(headers, k), "")) != norm(v)
            }
            if not changes:
                return "duplicate", created
            sheet_row = self._sheet_row_of(matches[0])
            for k, v in changes.items():
                self._update_cell(sheet_row, self._header_index(headers, k) + 1, v)
            return "updated", created

        values = [""] * len(headers)
        for k, v in row.items():
            values[self._header_index(headers, k)] = v
        self._append_row(values)
        return "added", created

    def _real_header(self, headers, name):
        i = self._header_index(headers, name)
        return headers[i] if i is not None else name

    def _sheet_row_of(self, record_index: int) -> int:
        """1-based sheet row of the Nth non-empty record (header is row 1)."""
        values = self._values()
        seen = -1
        for i, row in enumerate(values[1:], start=2):
            if any(str(c).strip() for c in row):
                seen += 1
                if seen == record_index:
                    return i
        raise IndexError(record_index)

    def update_record(self, record_index: int, changes: Dict[str, str]):
        self.ensure_columns(list(changes))
        headers = self.headers()
        sheet_row = self._sheet_row_of(record_index)
        for k, v in changes.items():
            self._update_cell(sheet_row, self._header_index(headers, k) + 1, str(v))

    def delete_record(self, record_index: int):
        self._delete_row(self._sheet_row_of(record_index))


class GoogleSheetStore(Store):
    SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

    def __init__(self, credentials_file: Path, spreadsheet_id: str, worksheet_name: str = ""):
        import gspread
        from google.oauth2.service_account import Credentials

        if not Path(credentials_file).exists():
            raise FileNotFoundError(
                f"Google credentials file not found: {credentials_file}. See README.md, 'Google Sheets setup'."
            )
        if not spreadsheet_id:
            raise ValueError("SPREADSHEET_ID is empty. Put your sheet's ID in the .env file.")
        creds = Credentials.from_service_account_file(str(credentials_file), scopes=self.SCOPES)
        book = gspread.authorize(creds).open_by_key(spreadsheet_id)
        self.ws = book.worksheet(worksheet_name) if worksheet_name else book.sheet1
        logger.info("Connected to Google Sheet: %s / %s", book.title, self.ws.title)
        self._ensure_base_columns()

    def _values(self):
        return self.ws.get_all_values()

    def _set_header(self, col, name):
        if col > self.ws.col_count:
            self.ws.add_cols(col - self.ws.col_count)
        self.ws.update_cell(1, col, name)

    def _append_row(self, values):
        self.ws.append_row(values, value_input_option="RAW", table_range="A1")

    def _update_cell(self, row, col, value):
        self.ws.update_cell(row, col, value)

    def _delete_row(self, row):
        self.ws.delete_rows(row)


class CsvStore(Store):
    """Local stand-in for the Google Sheet, for testing without Google credentials."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write([list(BASE_COLUMNS)])
        self._ensure_base_columns()

    def _values(self):
        with open(self.path, encoding="utf-8-sig", newline="") as f:
            return [row for row in csv.reader(f)]

    def _write(self, values):
        with open(self.path, "w", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerows(values)

    def _set_header(self, col, name):
        values = self._values() or [[]]
        header = values[0] + [""] * (col - len(values[0]))
        header[col - 1] = name
        values[0] = header
        self._write(values)

    def _append_row(self, row):
        values = self._values()
        values.append(row)
        self._write(values)

    def _update_cell(self, row, col, value):
        values = self._values()
        while len(values) < row:
            values.append([])
        r = values[row - 1] + [""] * max(0, col - len(values[row - 1]))
        r[col - 1] = value
        values[row - 1] = r
        self._write(values)

    def _delete_row(self, row):
        values = self._values()
        del values[row - 1]
        self._write(values)


def make_store(settings, force_local: bool = False) -> Store:
    if force_local or settings.storage == "local":
        logger.info("Using local CSV storage: %s", settings.local_csv)
        return CsvStore(settings.local_csv)
    return GoogleSheetStore(settings.credentials_file, settings.spreadsheet_id, settings.worksheet_name)
