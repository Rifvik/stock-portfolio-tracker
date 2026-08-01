"""
Import parser for CSV and Excel (.xlsx/.xls) portfolio files.
Supports flexible header mapping.
"""
import csv
import logging
from datetime import datetime, date
from typing import List, Tuple, Dict, Any, Optional

from app.models import Position

logger = logging.getLogger(__name__)

HEADER_ALIASES = {
    "ticker": ["ticker", "symbol", "stock", "code", "stock ticker"],
    "exchange": ["exchange", "exchange_suffix", "suffix", "market", "exch"],
    "quantity": ["quantity", "qty", "shares", "units", "amount"],
    "avg_buy_price": ["avg buy price", "avg_buy_price", "buy price", "cost price", "price", "avg buy", "cost/share"],
    "currency": ["currency", "ccy", "curr"],
    "purchase_date": ["purchase date", "purchase_date", "date", "buy date"],
    "notes": ["notes", "note", "comments", "description"],
}


def _normalise_header(h: str) -> str:
    return str(h).strip().lower().replace("_", " ")


def _match_headers(row_headers: List[str]) -> Dict[str, int]:
    """Map canonical field names to column indices in the input file."""
    mapping = {}
    norm_headers = [_normalise_header(h) for h in row_headers]

    for field, aliases in HEADER_ALIASES.items():
        for alias in aliases:
            if alias in norm_headers:
                mapping[field] = norm_headers.index(alias)
                break
    return mapping


def _parse_row(row: List[Any], mapping: Dict[str, int]) -> Optional[Position]:
    """Parse a single row into a Position model."""
    ticker_idx = mapping.get("ticker")
    qty_idx = mapping.get("quantity")
    price_idx = mapping.get("avg_buy_price")

    if ticker_idx is None or qty_idx is None or price_idx is None:
        return None

    if ticker_idx >= len(row) or qty_idx >= len(row) or price_idx >= len(row):
        return None

    raw_ticker = str(row[ticker_idx]).strip().upper()
    if not raw_ticker:
        return None

    # Handle suffix embedded in ticker (e.g., RELIANCE.NS)
    exchange_suffix = ""
    if "." in raw_ticker:
        parts = raw_ticker.rsplit(".", 1)
        base_ticker = parts[0]
        exchange_suffix = "." + parts[1]
    else:
        base_ticker = raw_ticker

    if "exchange" in mapping and mapping["exchange"] < len(row):
        custom_exch = str(row[mapping["exchange"]]).strip()
        if custom_exch and custom_exch.upper() != "US":
            if not custom_exch.startswith("."):
                exchange_suffix = "." + custom_exch
            else:
                exchange_suffix = custom_exch

    try:
        quantity = float(str(row[qty_idx]).replace(",", "").strip())
        avg_buy_price = float(str(row[price_idx]).replace(",", "").replace("$", "").replace("₹", "").strip())
    except (ValueError, TypeError):
        return None

    currency = "USD"
    if exchange_suffix == ".NS" or exchange_suffix == ".BO":
        currency = "INR"
    elif exchange_suffix == ".SI":
        currency = "SGD"

    if "currency" in mapping and mapping["currency"] < len(row):
        user_ccy = str(row[mapping["currency"]]).strip().upper()
        if user_ccy:
            currency = user_ccy

    purchase_date = None
    if "purchase_date" in mapping and mapping["purchase_date"] < len(row):
        raw_date = row[mapping["purchase_date"]]
        if isinstance(raw_date, (datetime, date)):
            purchase_date = raw_date if isinstance(raw_date, date) else raw_date.date()
        elif raw_date:
            date_str = str(raw_date).strip()
            for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y"):
                try:
                    purchase_date = datetime.strptime(date_str, fmt).date()
                    break
                except ValueError:
                    pass

    notes = ""
    if "notes" in mapping and mapping["notes"] < len(row):
        notes = str(row[mapping["notes"]]).strip()

    return Position(
        ticker=base_ticker,
        exchange_suffix=exchange_suffix,
        quantity=quantity,
        avg_buy_price=avg_buy_price,
        currency=currency,
        purchase_date=purchase_date,
        notes=notes
    )


def parse_portfolio_file(file_path: str) -> Tuple[List[Position], List[str]]:
    """
    Parse CSV or Excel file and return a tuple of (positions_list, error_messages).
    """
    positions: List[Position] = []
    errors: List[str] = []

    ext = file_path.lower().rsplit(".", 1)[-1]

    if ext == "csv":
        try:
            with open(file_path, "r", encoding="utf-8-sig") as f:
                reader = csv.reader(f)
                rows = list(reader)
                if not rows:
                    return [], ["File is empty."]

                mapping = _match_headers(rows[0])
                if "ticker" not in mapping or "quantity" not in mapping or "avg_buy_price" not in mapping:
                    return [], ["Missing required headers (Ticker/Symbol, Quantity/Qty, Avg Buy Price)."]

                for i, row in enumerate(rows[1:], start=2):
                    if not row or not any(row):
                        continue
                    pos = _parse_row(row, mapping)
                    if pos:
                        positions.append(pos)
                    else:
                        errors.append(f"Row {i}: Could not parse valid position data.")
        except Exception as exc:
            return [], [f"Failed to read CSV file: {exc}"]

    elif ext in ("xlsx", "xls"):
        try:
            import openpyxl
            wb = openpyxl.load_workbook(file_path, data_only=True)
            sheet = wb.active
            rows = [[cell.value for cell in row] for row in sheet.iter_rows()]
            if not rows:
                return [], ["Sheet is empty."]

            headers = [str(cell) if cell is not None else "" for cell in rows[0]]
            mapping = _match_headers(headers)
            if "ticker" not in mapping or "quantity" not in mapping or "avg_buy_price" not in mapping:
                return [], ["Missing required headers (Ticker/Symbol, Quantity/Qty, Avg Buy Price)."]

            for i, row in enumerate(rows[1:], start=2):
                if not row or not any(r is not None for r in row):
                    continue
                pos = _parse_row(row, mapping)
                if pos:
                    positions.append(pos)
                else:
                    errors.append(f"Row {i}: Could not parse valid position data.")
        except ImportError:
            return [], ["openpyxl package is required for Excel files."]
        except Exception as exc:
            return [], [f"Failed to read Excel file: {exc}"]
    else:
        return [], ["Unsupported file format. Please choose a .csv or .xlsx file."]

    return positions, errors
