use crate::models::Position;
use calamine::{open_workbook_auto, Data, Reader};
use chrono::NaiveDate;
use serde::Serialize;
use std::collections::HashMap;
use std::path::Path;

#[derive(Debug, Clone, Serialize)]
pub struct ImportPreview {
    pub positions: Vec<Position>,
    pub errors: Vec<String>,
    pub source_file: String,
}

const HEADER_ALIASES: &[(&str, &[&str])] = &[
    (
        "ticker",
        &[
            "ticker",
            "symbol",
            "stock",
            "code",
            "stock ticker",
            "instrument",
            "scrip",
        ],
    ),
    (
        "exchange",
        &["exchange", "exchange suffix", "suffix", "market", "exch"],
    ),
    (
        "quantity",
        &["quantity", "qty", "qty.", "shares", "units", "amount", "position"],
    ),
    (
        "avg_buy_price",
        &[
            "avg buy price",
            "buy price",
            "cost price",
            "price",
            "avg buy",
            "cost/share",
            "avg. cost",
            "avg cost",
            "cost basis price",
        ],
    ),
    ("currency", &["currency", "ccy", "curr"]),
    (
        "purchase_date",
        &["purchase date", "date", "buy date", "trade date"],
    ),
    ("notes", &["notes", "note", "comments", "description"]),
];

fn normalise_header(h: &str) -> String {
    h.trim()
        .trim_start_matches('\u{feff}')
        .to_lowercase()
        .replace('_', " ")
}

fn match_headers(headers: &[String]) -> HashMap<&'static str, usize> {
    let norm: Vec<String> = headers.iter().map(|h| normalise_header(h)).collect();
    let mut map = HashMap::new();
    for &(field, aliases) in HEADER_ALIASES {
        for &alias in aliases {
            if let Some(idx) = norm.iter().position(|h| h == alias) {
                map.insert(field, idx);
                break;
            }
        }
    }
    map
}

fn parse_float_clean(raw: &str) -> Option<f64> {
    let cleaned: String = raw
        .chars()
        .filter(|c| c.is_ascii_digit() || *c == '.' || *c == '-')
        .collect();
    let v = cleaned.parse::<f64>().ok()?;
    (v.is_finite() && v > 0.0).then_some(v)
}

fn parse_date_clean(raw: &str) -> Option<String> {
    let s = raw.trim();
    if s.is_empty() {
        return None;
    }
    for fmt in ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%Y/%m/%d"] {
        if let Ok(d) = NaiveDate::parse_from_str(s, fmt) {
            return Some(d.format("%Y-%m-%d").to_string());
        }
    }
    // Excel serial date number fallback
    if let Ok(serial) = s.parse::<f64>() {
        if serial > 20000.0 && serial < 80000.0 {
            if let Some(base) = NaiveDate::from_ymd_opt(1899, 12, 30) {
                if let Some(d) = base.checked_add_days(chrono::Days::new(serial as u64)) {
                    return Some(d.format("%Y-%m-%d").to_string());
                }
            }
        }
    }
    None
}

fn parse_row(row: &[String], mapping: &HashMap<&'static str, usize>) -> Option<Position> {
    let t_idx = *mapping.get("ticker")?;
    let q_idx = *mapping.get("quantity")?;
    let p_idx = *mapping.get("avg_buy_price")?;

    let raw_ticker = row.get(t_idx)?.trim().to_uppercase();
    if raw_ticker.is_empty() {
        return None;
    }

    let (base_ticker, mut exchange_suffix) = if let Some((base, suf)) = raw_ticker.rsplit_once('.') {
        (base.to_string(), format!(".{suf}"))
    } else {
        (raw_ticker, String::new())
    };

    if let Some(&e_idx) = mapping.get("exchange") {
        if let Some(custom_exch) = row.get(e_idx) {
            let ce = custom_exch.trim();
            if !ce.is_empty() && ce.to_uppercase() != "US" {
                exchange_suffix = if ce.starts_with('.') {
                    ce.to_uppercase()
                } else if ce.eq_ignore_ascii_case("NSE") {
                    ".NS".to_string()
                } else if ce.eq_ignore_ascii_case("BSE") {
                    ".BO".to_string()
                } else if ce.eq_ignore_ascii_case("SGX") {
                    ".SI".to_string()
                } else {
                    format!(".{}", ce.to_uppercase())
                };
            }
        }
    }

    let quantity = parse_float_clean(row.get(q_idx)?)?;
    let avg_buy_price = parse_float_clean(row.get(p_idx)?)?;

    let mut currency = match exchange_suffix.as_str() {
        ".NS" | ".BO" => "INR".to_string(),
        ".SI" => "SGD".to_string(),
        _ => "USD".to_string(),
    };

    if let Some(&c_idx) = mapping.get("currency") {
        if let Some(uc) = row.get(c_idx) {
            let trimmed = uc.trim().to_uppercase();
            if !trimmed.is_empty() {
                currency = trimmed;
            }
        }
    }

    let purchase_date = mapping
        .get("purchase_date")
        .and_then(|&d_idx| row.get(d_idx))
        .and_then(|s| parse_date_clean(s));

    let notes = mapping
        .get("notes")
        .and_then(|&n_idx| row.get(n_idx))
        .map(|s| s.trim().to_string())
        .unwrap_or_default();

    Some(Position {
        id: None,
        ticker: base_ticker,
        exchange_suffix,
        quantity,
        avg_buy_price,
        currency,
        purchase_date,
        notes,
    })
}

fn cell_to_string(cell: &Data) -> String {
    match cell {
        Data::Empty => String::new(),
        Data::String(s) => s.clone(),
        Data::Float(f) => f.to_string(),
        Data::Int(i) => i.to_string(),
        Data::Bool(b) => b.to_string(),
        Data::DateTime(dt) => dt.as_f64().to_string(),
        Data::DateTimeIso(s) | Data::DurationIso(s) => s.clone(),
        Data::Error(_) => String::new(),
    }
}

pub fn parse_portfolio_file(path: &Path) -> ImportPreview {
    let source_file = path.to_string_lossy().to_string();
    let ext = path
        .extension()
        .and_then(|e| e.to_str())
        .unwrap_or("")
        .to_lowercase();

    let mut rows: Vec<Vec<String>> = Vec::new();

    if ext == "csv" {
        let mut rdr = match csv::ReaderBuilder::new()
            .has_headers(false)
            .flexible(true)
            .from_path(path)
        {
            Ok(r) => r,
            Err(e) => {
                return ImportPreview {
                    positions: Vec::new(),
                    errors: vec![format!("Failed to read CSV file: {e}")],
                    source_file,
                };
            }
        };
        for rec in rdr.records().flatten() {
            rows.push(rec.iter().map(|s| s.to_string()).collect());
        }
    } else if matches!(ext.as_str(), "xlsx" | "xls" | "ods") {
        let mut wb = match open_workbook_auto(path) {
            Ok(w) => w,
            Err(e) => {
                return ImportPreview {
                    positions: Vec::new(),
                    errors: vec![format!("Failed to open spreadsheet: {e}")],
                    source_file,
                };
            }
        };
        let Some(first_sheet) = wb.sheet_names().first().cloned() else {
            return ImportPreview {
                positions: Vec::new(),
                errors: vec!["Workbook contains no sheets.".to_string()],
                source_file,
            };
        };
        if let Ok(range) = wb.worksheet_range(&first_sheet) {
            for r in range.rows() {
                rows.push(r.iter().map(cell_to_string).collect());
            }
        }
    } else {
        return ImportPreview {
            positions: Vec::new(),
            errors: vec!["Unsupported file format. Choose .csv, .xlsx, .xls, or .ods.".to_string()],
            source_file,
        };
    }

    if rows.is_empty() {
        return ImportPreview {
            positions: Vec::new(),
            errors: vec!["File is empty.".to_string()],
            source_file,
        };
    }

    let mapping = match_headers(&rows[0]);
    if !mapping.contains_key("ticker")
        || !mapping.contains_key("quantity")
        || !mapping.contains_key("avg_buy_price")
    {
        return ImportPreview {
            positions: Vec::new(),
            errors: vec![
                "Missing required headers (Ticker/Symbol, Quantity/Qty, Avg Buy Price).".to_string(),
            ],
            source_file,
        };
    }

    let mut positions = Vec::new();
    let mut errors = Vec::new();
    for (idx, row) in rows.iter().enumerate().skip(1) {
        if row.iter().all(|c| c.trim().is_empty()) {
            continue;
        }
        if let Some(pos) = parse_row(row, &mapping) {
            positions.push(pos);
        } else {
            errors.push(format!("Row {}: Could not parse valid position.", idx + 1));
        }
    }

    ImportPreview {
        positions,
        errors,
        source_file,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;

    #[test]
    fn parses_csv_with_us_india_and_singapore_tickers() {
        let tmp = std::env::temp_dir().join(format!("stock_imp_{}.csv", std::process::id()));
        fs::write(
            &tmp,
            "Symbol,Qty,Avg Buy Price,Purchase Date,Notes\nAAPL,10,$185.50,2024-05-10,Core US\nRELIANCE.NS,25,₹2850,15/06/2024,India Bluechip\nD05.SI,100,35.40,2025-01-12,SGX Bank\n",
        )
        .unwrap();

        let prev = parse_portfolio_file(&tmp);
        assert!(prev.errors.is_empty());
        assert_eq!(prev.positions.len(), 3);
        assert_eq!(prev.positions[0].currency, "USD");
        assert_eq!(prev.positions[1].currency, "INR");
        assert_eq!(prev.positions[1].exchange_suffix, ".NS");
        assert_eq!(prev.positions[2].currency, "SGD");
        let _ = fs::remove_file(&tmp);
    }
}
