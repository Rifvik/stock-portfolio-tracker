"""
Unit tests for portfolio CSV and Excel import logic.
"""
import sys
import os
import tempfile
import csv

if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.importer import parse_portfolio_file


def test_csv_import():
    with tempfile.NamedTemporaryFile("w", delete=False, suffix=".csv", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Symbol", "Quantity", "Avg Buy Price", "Currency", "Notes"])
        writer.writerow(["AAPL", "10", "150.5", "USD", "Apple investment"])
        writer.writerow(["RELIANCE.NS", "50", "2400.0", "INR", "Reliance NSE"])
        writer.writerow(["D05.SI", "100", "32.0", "SGD", "DBS SGX"])
        temp_path = f.name

    try:
        positions, errors = parse_portfolio_file(temp_path)
        assert len(positions) == 3, f"Expected 3 positions, got {len(positions)}"
        assert len(errors) == 0, f"Expected 0 errors, got {len(errors)}"

        assert positions[0].ticker == "AAPL" and positions[0].exchange_suffix == ""
        assert positions[1].ticker == "RELIANCE" and positions[1].exchange_suffix == ".NS"
        assert positions[2].ticker == "D05" and positions[2].exchange_suffix == ".SI"

        print("✔ CSV Import Test Passed")
    finally:
        os.remove(temp_path)


def test_excel_import():
    try:
        import openpyxl
    except ImportError:
        print("⚠ openpyxl not installed, skipping Excel test")
        return

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Ticker", "Qty", "Price", "Exchange"])
    ws.append(["NVDA", "25", "450.0", ""])
    ws.append(["INFY", "100", "1500.0", ".NS"])

    with tempfile.NamedTemporaryFile("wb", delete=False, suffix=".xlsx") as f:
        wb.save(f.name)
        temp_path = f.name

    try:
        positions, errors = parse_portfolio_file(temp_path)
        assert len(positions) == 2, f"Expected 2 positions, got {len(positions)}"
        assert len(errors) == 0, f"Expected 0 errors, got {len(errors)}"

        assert positions[0].ticker == "NVDA"
        assert positions[1].ticker == "INFY" and positions[1].exchange_suffix == ".NS"

        print("✔ Excel Import Test Passed")
    finally:
        os.remove(temp_path)


def main():
    print("Running Import Unit Tests...")
    test_csv_import()
    test_excel_import()
    print("All Import Tests Passed! ✔")


if __name__ == "__main__":
    main()
