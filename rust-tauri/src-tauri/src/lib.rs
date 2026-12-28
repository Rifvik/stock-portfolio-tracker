pub mod analytics;
pub mod db;
pub mod importer;
pub mod market;
pub mod models;

use analytics::build_portfolio_snapshot;
use chrono::Local;
use db::{
    add_alert, add_position, add_positions_batch, default_db_path, delete_alert, delete_position,
    export_positions_csv, get_all_alerts, get_all_positions, load_settings, save_settings,
    update_alert_flags, update_position,
};
use importer::{parse_portfolio_file, ImportPreview};
use market::MarketClient;
use models::{AppSettings, HistorySeries, PortfolioSnapshot, Position, PriceAlert, Quote};
use serde::Serialize;
use std::collections::HashMap;
use std::path::PathBuf;
use std::sync::{Arc, Mutex};
use tauri::menu::{Menu, MenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::{AppHandle, Emitter, Manager, State, WindowEvent};

pub struct SharedMarketCache {
    pub quotes: HashMap<String, Quote>,
    pub fx_rates: HashMap<String, f64>,
    pub last_refresh: Option<String>,
    pub settings: AppSettings,
}

pub struct AppState {
    pub db_path: PathBuf,
    pub market: Arc<MarketClient>,
    pub cache: Arc<Mutex<SharedMarketCache>>,
}

#[derive(Debug, Clone, Serialize)]
pub struct BootstrapData {
    pub snapshot: PortfolioSnapshot,
    pub alerts: Vec<PriceAlert>,
    pub settings: AppSettings,
}

#[derive(Debug, Clone, Serialize)]
pub struct ValidationResult {
    pub valid: bool,
    pub name: String,
    pub currency: String,
    pub price: Option<f64>,
}

fn compute_snapshot(state: &AppState) -> Result<PortfolioSnapshot, String> {
    let positions = get_all_positions(&state.db_path)?;
    let alerts = get_all_alerts(&state.db_path).unwrap_or_default();
    let guard = state.cache.lock().map_err(|_| "Cache lock poisoned")?;
    Ok(build_portfolio_snapshot(
        &positions,
        &guard.quotes,
        &guard.fx_rates,
        &guard.settings.display_currency,
        &alerts,
        guard.last_refresh.clone(),
    ))
}

async fn do_refresh(app: &AppHandle, state: &AppState) -> Result<PortfolioSnapshot, String> {
    let positions = get_all_positions(&state.db_path)?;
    let display_ccy = state
        .cache
        .lock()
        .map_err(|_| "Cache lock poisoned")?
        .settings
        .display_currency
        .clone();

    let symbols: Vec<String> = positions.iter().map(|p| p.full_symbol()).collect();
    let currencies: Vec<String> = positions.iter().map(|p| p.currency.clone()).collect();

    let (quotes, fx) = state
        .market
        .refresh_all(&symbols, &currencies, &display_ccy)
        .await;
    let now_str = Local::now().format("%H:%M:%S").to_string();

    {
        let mut guard = state.cache.lock().map_err(|_| "Cache lock poisoned")?;
        guard.quotes = quotes;
        guard.fx_rates = fx;
        guard.last_refresh = Some(now_str);
    }

    let snap = compute_snapshot(state)?;
    let _ = app.emit("portfolio-updated", &snap);
    Ok(snap)
}

#[tauri::command]
fn get_bootstrap(state: State<'_, AppState>) -> Result<BootstrapData, String> {
    let snapshot = compute_snapshot(&state)?;
    let alerts = get_all_alerts(&state.db_path).unwrap_or_default();
    let settings = state
        .cache
        .lock()
        .map_err(|_| "Cache lock poisoned")?
        .settings
        .clone();
    Ok(BootstrapData {
        snapshot,
        alerts,
        settings,
    })
}

#[tauri::command]
async fn refresh_quotes(
    app: AppHandle,
    state: State<'_, AppState>,
) -> Result<PortfolioSnapshot, String> {
    do_refresh(&app, &state).await
}

#[tauri::command]
async fn validate_ticker(
    state: State<'_, AppState>,
    symbol: String,
) -> Result<ValidationResult, String> {
    let (valid, name, currency, price) = state.market.validate_ticker(&symbol).await;
    Ok(ValidationResult {
        valid,
        name,
        currency,
        price,
    })
}

#[tauri::command]
async fn save_position_and_refresh(
    app: AppHandle,
    state: State<'_, AppState>,
    position: Position,
) -> Result<PortfolioSnapshot, String> {
    if position.id.is_some() {
        update_position(&state.db_path, &position)?;
    } else {
        add_position(&state.db_path, position)?;
    }
    do_refresh(&app, &state).await
}

#[tauri::command]
fn remove_position(state: State<'_, AppState>, id: i64) -> Result<PortfolioSnapshot, String> {
    delete_position(&state.db_path, id)?;
    compute_snapshot(&state)
}

#[tauri::command]
async fn update_app_settings(
    app: AppHandle,
    state: State<'_, AppState>,
    settings: AppSettings,
) -> Result<PortfolioSnapshot, String> {
    save_settings(&state.db_path, &settings)?;
    let ccy_changed = {
        let mut g = state.cache.lock().map_err(|_| "Cache lock poisoned")?;
        let changed = g.settings.display_currency != settings.display_currency;
        g.settings = settings;
        changed
    };
    if ccy_changed {
        do_refresh(&app, &state).await
    } else {
        compute_snapshot(&state)
    }
}

#[tauri::command]
async fn get_symbol_history(
    state: State<'_, AppState>,
    symbol: String,
    range: String,
    benchmark: Option<String>,
) -> Result<HistorySeries, String> {
    state
        .market
        .fetch_history_series(&symbol, &range, benchmark.as_deref())
        .await
}

#[tauri::command]
fn create_price_alert(
    state: State<'_, AppState>,
    alert: PriceAlert,
) -> Result<Vec<PriceAlert>, String> {
    add_alert(&state.db_path, alert)?;
    get_all_alerts(&state.db_path)
}

#[tauri::command]
fn toggle_price_alert(
    state: State<'_, AppState>,
    id: i64,
    enabled: bool,
) -> Result<Vec<PriceAlert>, String> {
    update_alert_flags(&state.db_path, id, enabled, false)?;
    get_all_alerts(&state.db_path)
}

#[tauri::command]
fn remove_price_alert(state: State<'_, AppState>, id: i64) -> Result<Vec<PriceAlert>, String> {
    delete_alert(&state.db_path, id)?;
    get_all_alerts(&state.db_path)
}

#[tauri::command]
async fn pick_and_parse_import() -> Result<Option<ImportPreview>, String> {
    tauri::async_runtime::spawn_blocking(|| {
        let picked = rfd::FileDialog::new()
            .set_title("Import Portfolio (CSV or Excel)")
            .add_filter("Portfolio Files", &["csv", "xlsx", "xls", "ods"])
            .pick_file();
        picked.map(|p| parse_portfolio_file(&p))
    })
    .await
    .map_err(|e| e.to_string())
}

#[tauri::command]
async fn confirm_import_positions(
    app: AppHandle,
    state: State<'_, AppState>,
    positions: Vec<Position>,
) -> Result<PortfolioSnapshot, String> {
    add_positions_batch(&state.db_path, &positions)?;
    do_refresh(&app, &state).await
}

#[tauri::command]
async fn export_portfolio_csv_dialog(state: State<'_, AppState>) -> Result<Option<String>, String> {
    let positions = get_all_positions(&state.db_path)?;
    tauri::async_runtime::spawn_blocking(move || {
        let picked = rfd::FileDialog::new()
            .set_title("Export Portfolio to CSV")
            .set_file_name("portfolio-export.csv")
            .add_filter("CSV Files", &["csv"])
            .save_file();
        let Some(path) = picked else {
            return Ok(None);
        };
        export_positions_csv(&positions, &path)?;
        Ok(Some(path.to_string_lossy().to_string()))
    })
    .await
    .map_err(|e| e.to_string())?
}

pub fn run() {
    tauri::Builder::default()
        .setup(|app| {
            let db_path = default_db_path();
            let _ = db::init_db_at(&db_path);
            let settings = load_settings(&db_path);
            let market = Arc::new(MarketClient::new());
            let (cached_quotes, cached_fx) = market.load_cached_quotes_and_fx();

            let cache = Arc::new(Mutex::new(SharedMarketCache {
                quotes: cached_quotes,
                fx_rates: cached_fx,
                last_refresh: None,
                settings,
            }));

            app.manage(AppState {
                db_path: db_path.clone(),
                market: Arc::clone(&market),
                cache: Arc::clone(&cache),
            });

            // Native Windows System Tray
            let open_i = MenuItem::with_id(app, "open", "Open Portfolio", true, None::<&str>)?;
            let refresh_i = MenuItem::with_id(app, "refresh", "Refresh Live Quotes", true, None::<&str>)?;
            let quit_i = MenuItem::with_id(app, "quit", "Quit", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&open_i, &refresh_i, &quit_i])?;

            let mut tray = TrayIconBuilder::with_id("stock-tray")
                .tooltip("Stock Portfolio Tracker v2")
                .menu(&menu)
                .show_menu_on_left_click(false)
                .on_menu_event(|app, ev| match ev.id.as_ref() {
                    "open" => {
                        if let Some(w) = app.get_webview_window("main") {
                            let _ = w.show();
                            let _ = w.unminimize();
                            let _ = w.set_focus();
                        }
                    }
                    "refresh" => {
                        let handle = app.clone();
                        tauri::async_runtime::spawn(async move {
                            let st = handle.state::<AppState>();
                            let _ = do_refresh(&handle, &st).await;
                        });
                    }
                    "quit" => app.exit(0),
                    _ => {}
                })
                .on_tray_icon_event(|tray, ev| {
                    if let TrayIconEvent::Click {
                        button: MouseButton::Left,
                        button_state: MouseButtonState::Up,
                        ..
                    } = ev
                    {
                        if let Some(w) = tray.app_handle().get_webview_window("main") {
                            let _ = w.show();
                            let _ = w.unminimize();
                            let _ = w.set_focus();
                        }
                    }
                });

            if let Some(icon) = app.default_window_icon() {
                tray = tray.icon(icon.clone());
            }
            tray.build(app)?;

            // Background auto-refresh loop (respects configured interval)
            let handle = app.handle().clone();
            tauri::async_runtime::spawn(async move {
                loop {
                    let secs = {
                        let st = handle.state::<AppState>();
                        let s = st
                            .cache
                            .lock()
                            .map(|g| g.settings.auto_refresh_secs)
                            .unwrap_or(60);
                        s
                    };
                    let sleep_s = if secs == 0 { 15 } else { secs.clamp(15, 3600) };
                    tokio::time::sleep(std::time::Duration::from_secs(sleep_s)).await;
                    if secs > 0 {
                        let st = handle.state::<AppState>();
                        let _ = do_refresh(&handle, &st).await;
                    }
                }
            });

            Ok(())
        })
        .on_window_event(|win, ev| {
            if let WindowEvent::CloseRequested { api, .. } = ev {
                let should_hide = win
                    .state::<AppState>()
                    .cache
                    .lock()
                    .map(|g| g.settings.minimize_to_tray)
                    .unwrap_or(true);
                if should_hide {
                    api.prevent_close();
                    let _ = win.hide();
                }
            }
        })
        .invoke_handler(tauri::generate_handler![
            get_bootstrap,
            refresh_quotes,
            validate_ticker,
            save_position_and_refresh,
            remove_position,
            update_app_settings,
            get_symbol_history,
            create_price_alert,
            toggle_price_alert,
            remove_price_alert,
            pick_and_parse_import,
            confirm_import_positions,
            export_portfolio_csv_dialog,
        ])
        .run(tauri::generate_context!())
        .expect("error while running Stock Portfolio Tracker v2");
}
