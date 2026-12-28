use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Position {
    pub id: Option<i64>,
    pub ticker: String,
    #[serde(default)]
    pub exchange_suffix: String,
    pub quantity: f64,
    pub avg_buy_price: f64,
    #[serde(default = "default_usd")]
    pub currency: String,
    #[serde(default)]
    pub purchase_date: Option<String>, // ISO YYYY-MM-DD
    #[serde(default)]
    pub notes: String,
}

fn default_usd() -> String {
    "USD".to_string()
}

impl Position {
    pub fn full_symbol(&self) -> String {
        format!("{}{}", self.ticker.trim().to_uppercase(), self.exchange_suffix.trim())
    }

    pub fn market_label(&self) -> &'static str {
        match self.exchange_suffix.trim().to_uppercase().as_str() {
            "" => "US",
            ".NS" => "India NSE",
            ".BO" => "India BSE",
            ".SI" => "Singapore SGX",
            ".L" => "London LSE",
            ".HK" => "Hong Kong",
            _ => "Global",
        }
    }

    pub fn total_cost(&self) -> f64 {
        self.quantity * self.avg_buy_price
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Quote {
    pub symbol: String,
    pub name: String,
    pub current_price: f64,
    pub previous_close: f64,
    pub day_change: f64,
    pub day_change_pct: f64,
    pub currency: String,
    pub last_updated: String,
    pub is_cached: bool,
    #[serde(default)]
    pub sparkline: Vec<f64>,
    #[serde(default)]
    pub fifty_two_week_high: Option<f64>,
    #[serde(default)]
    pub fifty_two_week_low: Option<f64>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PriceAlert {
    pub id: Option<i64>,
    pub symbol: String,
    /// "above" | "below" | "pct_drop"
    pub condition: String,
    pub target_value: f64,
    #[serde(default = "default_true")]
    pub enabled: bool,
    #[serde(default)]
    pub triggered: bool,
    #[serde(default)]
    pub note: String,
}

fn default_true() -> bool {
    true
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ChartPoint {
    pub date: String,
    pub close: f64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HistorySeries {
    pub symbol: String,
    pub name: String,
    pub currency: String,
    pub points: Vec<ChartPoint>,
    pub benchmark_symbol: Option<String>,
    pub benchmark_points: Vec<ChartPoint>,
}

#[derive(Debug, Clone, Serialize)]
pub struct EnrichedPosition {
    pub position: Position,
    pub full_symbol: String,
    pub market: String,
    pub quote: Option<Quote>,
    pub current_price: f64,
    pub total_cost_native: f64,
    pub total_value_native: f64,
    pub unrealized_pnl_native: f64,
    pub unrealized_pnl_pct: f64,
    pub day_change_native: f64,
    pub day_change_pct: f64,
    pub fx_rate: f64,
    pub total_cost_display: f64,
    pub total_value_display: f64,
    pub unrealized_pnl_display: f64,
    pub day_change_display: f64,
    pub weight_pct: f64,
    pub holding_days: Option<i64>,
    pub tax_bracket: String,
    pub estimated_tax_display: f64,
}

#[derive(Debug, Clone, Serialize)]
pub struct AllocationSlice {
    pub label: String,
    pub value_display: f64,
    pub pct: f64,
}

#[derive(Debug, Clone, Serialize)]
pub struct MarketStatus {
    pub code: String,
    pub name: String,
    pub is_open: bool,
    pub detail: String,
}

#[derive(Debug, Clone, Serialize)]
pub struct PortfolioSnapshot {
    pub display_currency: String,
    pub positions: Vec<EnrichedPosition>,
    pub total_value_display: f64,
    pub total_cost_display: f64,
    pub total_pnl_display: f64,
    pub total_pnl_pct: f64,
    pub daily_pnl_display: f64,
    pub daily_pnl_pct: f64,
    pub xirr_pct: Option<f64>,
    pub estimated_total_tax_display: f64,
    pub has_cached_data: bool,
    pub last_refresh: Option<String>,
    pub by_market: Vec<AllocationSlice>,
    pub by_currency: Vec<AllocationSlice>,
    pub market_hours: Vec<MarketStatus>,
    pub triggered_alerts: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AppSettings {
    pub display_currency: String,
    pub auto_refresh_secs: u64,
    pub minimize_to_tray: bool,
}

impl Default for AppSettings {
    fn default() -> Self {
        Self {
            display_currency: "USD".to_string(),
            auto_refresh_secs: 60,
            minimize_to_tray: true,
        }
    }
}
