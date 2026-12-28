use crate::models::{AppSettings, Position, PriceAlert};
use rusqlite::{params, Connection};
use std::fs;
use std::path::{Path, PathBuf};

pub fn app_data_dir() -> PathBuf {
    let base = std::env::var("APPDATA")
        .or_else(|_| std::env::var("HOME"))
        .unwrap_or_else(|_| ".".to_string());
    let dir = PathBuf::from(base).join("StockPortfolioTracker");
    let _ = fs::create_dir_all(&dir);
    dir
}

pub fn default_db_path() -> PathBuf {
    app_data_dir().join("portfolio.db")
}

pub fn init_db_at(path: &Path) -> Result<Connection, String> {
    if let Some(parent) = path.parent() {
        if !parent.as_os_str().is_empty() {
            fs::create_dir_all(parent).map_err(|e| format!("Failed creating DB dir: {e}"))?;
        }
    }
    let conn = Connection::open(path).map_err(|e| format!("Failed opening portfolio DB: {e}"))?;
    conn.execute_batch(
        "PRAGMA journal_mode=WAL;
         PRAGMA foreign_keys=ON;

         CREATE TABLE IF NOT EXISTS schema_version (
             version INTEGER NOT NULL
         );

         CREATE TABLE IF NOT EXISTS positions (
             id              INTEGER PRIMARY KEY AUTOINCREMENT,
             ticker          TEXT    NOT NULL,
             exchange_suffix TEXT    NOT NULL DEFAULT '',
             quantity        REAL    NOT NULL,
             avg_buy_price   REAL    NOT NULL,
             currency        TEXT    NOT NULL DEFAULT 'USD',
             purchase_date   TEXT,
             notes           TEXT    DEFAULT ''
         );

         CREATE TABLE IF NOT EXISTS price_alerts (
             id           INTEGER PRIMARY KEY AUTOINCREMENT,
             symbol       TEXT    NOT NULL,
             condition    TEXT    NOT NULL,
             target_value REAL    NOT NULL,
             enabled      INTEGER NOT NULL DEFAULT 1,
             triggered    INTEGER NOT NULL DEFAULT 0,
             note         TEXT    NOT NULL DEFAULT ''
         );

         CREATE TABLE IF NOT EXISTS app_settings (
             key   TEXT PRIMARY KEY,
             value TEXT NOT NULL
         );",
    )
    .map_err(|e| format!("Failed initializing schema: {e}"))?;

    let count: i64 = conn
        .query_row("SELECT COUNT(*) FROM schema_version", [], |r| r.get(0))
        .unwrap_or(0);
    if count == 0 {
        let _ = conn.execute("INSERT INTO schema_version (version) VALUES (2)", []);
    }
    Ok(conn)
}

pub fn get_all_positions(path: &Path) -> Result<Vec<Position>, String> {
    let conn = init_db_at(path)?;
    let mut stmt = conn
        .prepare(
            "SELECT id, ticker, exchange_suffix, quantity, avg_buy_price, currency, purchase_date, notes
             FROM positions ORDER BY id ASC",
        )
        .map_err(|e| e.to_string())?;

    let rows = stmt
        .query_map([], |r| {
            Ok(Position {
                id: Some(r.get(0)?),
                ticker: r.get(1)?,
                exchange_suffix: r.get::<_, String>(2).unwrap_or_default(),
                quantity: r.get(3)?,
                avg_buy_price: r.get(4)?,
                currency: r.get::<_, String>(5).unwrap_or_else(|_| "USD".to_string()),
                purchase_date: r.get(6)?,
                notes: r.get::<_, Option<String>>(7)?.unwrap_or_default(),
            })
        })
        .map_err(|e| e.to_string())?;

    let mut out = Vec::new();
    for item in rows {
        out.push(item.map_err(|e| e.to_string())?);
    }
    Ok(out)
}

pub fn add_position(path: &Path, mut pos: Position) -> Result<Position, String> {
    let conn = init_db_at(path)?;
    pos.ticker = pos.ticker.trim().to_uppercase();
    pos.exchange_suffix = pos.exchange_suffix.trim().to_string();
    pos.currency = pos.currency.trim().to_uppercase();
    conn.execute(
        "INSERT INTO positions (ticker, exchange_suffix, quantity, avg_buy_price, currency, purchase_date, notes)
         VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7)",
        params![
            pos.ticker,
            pos.exchange_suffix,
            pos.quantity,
            pos.avg_buy_price,
            pos.currency,
            pos.purchase_date,
            pos.notes,
        ],
    )
    .map_err(|e| format!("Failed inserting position: {e}"))?;
    pos.id = Some(conn.last_insert_rowid());
    Ok(pos)
}

pub fn add_positions_batch(path: &Path, positions: &[Position]) -> Result<usize, String> {
    let mut conn = init_db_at(path)?;
    let tx = conn.transaction().map_err(|e| e.to_string())?;
    let mut inserted = 0usize;
    for pos in positions {
        tx.execute(
            "INSERT INTO positions (ticker, exchange_suffix, quantity, avg_buy_price, currency, purchase_date, notes)
             VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7)",
            params![
                pos.ticker.trim().to_uppercase(),
                pos.exchange_suffix.trim(),
                pos.quantity,
                pos.avg_buy_price,
                pos.currency.trim().to_uppercase(),
                pos.purchase_date,
                pos.notes,
            ],
        )
        .map_err(|e| format!("Batch insert failed: {e}"))?;
        inserted += 1;
    }
    tx.commit().map_err(|e| e.to_string())?;
    Ok(inserted)
}

pub fn update_position(path: &Path, pos: &Position) -> Result<(), String> {
    let id = pos.id.ok_or("Cannot update position without id")?;
    let conn = init_db_at(path)?;
    conn.execute(
        "UPDATE positions SET ticker=?1, exchange_suffix=?2, quantity=?3, avg_buy_price=?4,
         currency=?5, purchase_date=?6, notes=?7 WHERE id=?8",
        params![
            pos.ticker.trim().to_uppercase(),
            pos.exchange_suffix.trim(),
            pos.quantity,
            pos.avg_buy_price,
            pos.currency.trim().to_uppercase(),
            pos.purchase_date,
            pos.notes,
            id,
        ],
    )
    .map_err(|e| format!("Update position failed: {e}"))?;
    Ok(())
}

pub fn delete_position(path: &Path, id: i64) -> Result<(), String> {
    let conn = init_db_at(path)?;
    conn.execute("DELETE FROM positions WHERE id = ?1", params![id])
        .map_err(|e| e.to_string())?;
    Ok(())
}

pub fn get_all_alerts(path: &Path) -> Result<Vec<PriceAlert>, String> {
    let conn = init_db_at(path)?;
    let mut stmt = conn
        .prepare("SELECT id, symbol, condition, target_value, enabled, triggered, note FROM price_alerts ORDER BY id DESC")
        .map_err(|e| e.to_string())?;
    let rows = stmt
        .query_map([], |r| {
            Ok(PriceAlert {
                id: Some(r.get(0)?),
                symbol: r.get(1)?,
                condition: r.get(2)?,
                target_value: r.get(3)?,
                enabled: r.get::<_, i64>(4)? != 0,
                triggered: r.get::<_, i64>(5)? != 0,
                note: r.get(6)?,
            })
        })
        .map_err(|e| e.to_string())?;

    let mut out = Vec::new();
    for item in rows {
        out.push(item.map_err(|e| e.to_string())?);
    }
    Ok(out)
}

pub fn add_alert(path: &Path, mut alert: PriceAlert) -> Result<PriceAlert, String> {
    let conn = init_db_at(path)?;
    alert.symbol = alert.symbol.trim().to_uppercase();
    conn.execute(
        "INSERT INTO price_alerts (symbol, condition, target_value, enabled, triggered, note)
         VALUES (?1, ?2, ?3, ?4, ?5, ?6)",
        params![
            alert.symbol,
            alert.condition,
            alert.target_value,
            if alert.enabled { 1 } else { 0 },
            if alert.triggered { 1 } else { 0 },
            alert.note,
        ],
    )
    .map_err(|e| e.to_string())?;
    alert.id = Some(conn.last_insert_rowid());
    Ok(alert)
}

pub fn update_alert_flags(path: &Path, id: i64, enabled: bool, triggered: bool) -> Result<(), String> {
    let conn = init_db_at(path)?;
    conn.execute(
        "UPDATE price_alerts SET enabled=?1, triggered=?2 WHERE id=?3",
        params![if enabled { 1 } else { 0 }, if triggered { 1 } else { 0 }, id],
    )
    .map_err(|e| e.to_string())?;
    Ok(())
}

pub fn delete_alert(path: &Path, id: i64) -> Result<(), String> {
    let conn = init_db_at(path)?;
    conn.execute("DELETE FROM price_alerts WHERE id=?1", params![id])
        .map_err(|e| e.to_string())?;
    Ok(())
}

pub fn load_settings(path: &Path) -> AppSettings {
    let Ok(conn) = init_db_at(path) else {
        return AppSettings::default();
    };
    let mut s = AppSettings::default();
    if let Ok(val) = conn.query_row::<String, _, _>(
        "SELECT value FROM app_settings WHERE key='display_currency'",
        [],
        |r| r.get(0),
    ) {
        s.display_currency = val;
    }
    if let Ok(val) = conn.query_row::<String, _, _>(
        "SELECT value FROM app_settings WHERE key='auto_refresh_secs'",
        [],
        |r| r.get(0),
    ) {
        if let Ok(n) = val.parse::<u64>() {
            s.auto_refresh_secs = n;
        }
    }
    if let Ok(val) = conn.query_row::<String, _, _>(
        "SELECT value FROM app_settings WHERE key='minimize_to_tray'",
        [],
        |r| r.get(0),
    ) {
        s.minimize_to_tray = val != "false";
    }
    s
}

pub fn save_settings(path: &Path, settings: &AppSettings) -> Result<(), String> {
    let conn = init_db_at(path)?;
    conn.execute(
        "INSERT OR REPLACE INTO app_settings (key, value) VALUES ('display_currency', ?1)",
        params![settings.display_currency],
    )
    .map_err(|e| e.to_string())?;
    conn.execute(
        "INSERT OR REPLACE INTO app_settings (key, value) VALUES ('auto_refresh_secs', ?1)",
        params![settings.auto_refresh_secs.to_string()],
    )
    .map_err(|e| e.to_string())?;
    conn.execute(
        "INSERT OR REPLACE INTO app_settings (key, value) VALUES ('minimize_to_tray', ?1)",
        params![if settings.minimize_to_tray { "true" } else { "false" }],
    )
    .map_err(|e| e.to_string())?;
    Ok(())
}

pub fn export_positions_csv(positions: &[Position], out_path: &Path) -> Result<(), String> {
    let mut wtr = csv::Writer::from_path(out_path).map_err(|e| format!("CSV create error: {e}"))?;
    wtr.write_record([
        "Ticker",
        "Exchange",
        "Quantity",
        "Avg Buy Price",
        "Currency",
        "Purchase Date",
        "Notes",
    ])
    .map_err(|e| e.to_string())?;
    for p in positions {
        wtr.write_record([
            p.ticker.as_str(),
            p.exchange_suffix.as_str(),
            &p.quantity.to_string(),
            &p.avg_buy_price.to_string(),
            p.currency.as_str(),
            p.purchase_date.as_deref().unwrap_or(""),
            p.notes.as_str(),
        ])
        .map_err(|e| e.to_string())?;
    }
    wtr.flush().map_err(|e| e.to_string())
}
