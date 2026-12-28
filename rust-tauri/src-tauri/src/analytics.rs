use crate::models::{
    AllocationSlice, EnrichedPosition, MarketStatus, PortfolioSnapshot, Position, PriceAlert, Quote,
};
use chrono::{Datelike, NaiveDate, Timelike, Utc, Weekday};
use std::collections::HashMap;

/// Compute live market open/closed badges for US (NYSE/NASDAQ), India (NSE/BSE), and Singapore (SGX).
pub fn current_market_hours() -> Vec<MarketStatus> {
    let now = Utc::now();
    let wd = now.weekday();
    let is_weekend = matches!(wd, Weekday::Sat | Weekday::Sun);
    let mins_utc = now.hour() * 60 + now.minute();

    // US Regular hours: 14:30 - 21:00 UTC (EST) / 13:30 - 20:00 UTC (EDT) -> approximate 13:30 - 21:00 UTC
    let us_open = !is_weekend && (810..1260).contains(&mins_utc);
    // India NSE/BSE: 09:15 - 15:30 IST = 03:45 - 10:00 UTC (225..600)
    let in_open = !is_weekend && (225..600).contains(&mins_utc);
    // Singapore SGX: 09:00 - 17:00 SGT = 01:00 - 09:00 UTC (60..540)
    let sg_open = !is_weekend && (60..540).contains(&mins_utc);

    vec![
        MarketStatus {
            code: "US".to_string(),
            name: "NYSE / NASDAQ".to_string(),
            is_open: us_open,
            detail: if us_open { "Open" } else { "Closed" }.to_string(),
        },
        MarketStatus {
            code: "IN".to_string(),
            name: "NSE / BSE".to_string(),
            is_open: in_open,
            detail: if in_open { "Open" } else { "Closed" }.to_string(),
        },
        MarketStatus {
            code: "SG".to_string(),
            name: "SGX".to_string(),
            is_open: sg_open,
            detail: if sg_open { "Open" } else { "Closed" }.to_string(),
        },
    ]
}

/// Estimate unrealized capital gains tax using regional rules (India STCG/LTCG, US STCG/LTCG, SGX 0%).
fn estimate_position_tax(
    exchange_suffix: &str,
    gain_display: f64,
    holding_days: Option<i64>,
) -> (String, f64) {
    let is_long_term = holding_days.map(|d| d >= 365).unwrap_or(false);
    match exchange_suffix.to_uppercase().as_str() {
        ".SI" => ("SGX · 0% Cap Gains".to_string(), 0.0),
        ".NS" | ".BO" => {
            if gain_display <= 0.0 {
                return (
                    if is_long_term {
                        "India LTCG (Loss)"
                    } else {
                        "India STCG (Loss)"
                    }
                    .to_string(),
                    0.0,
                );
            }
            if is_long_term {
                ("India LTCG 12.5%".to_string(), gain_display * 0.125)
            } else {
                ("India STCG 20%".to_string(), gain_display * 0.20)
            }
        }
        "" => {
            if gain_display <= 0.0 {
                return (
                    if is_long_term {
                        "US LTCG (Loss)"
                    } else {
                        "US STCG (Loss)"
                    }
                    .to_string(),
                    0.0,
                );
            }
            if is_long_term {
                ("US LTCG ~15%".to_string(), gain_display * 0.15)
            } else {
                ("US STCG ~24%".to_string(), gain_display * 0.24)
            }
        }
        _ => {
            if gain_display <= 0.0 {
                ("Global (Loss)".to_string(), 0.0)
            } else {
                ("Global Est. 15%".to_string(), gain_display * 0.15)
            }
        }
    }
}

/// Compute annualized XIRR (%) via Newton-Raphson across dated portfolio cashflows.
/// Outflows (buys) are negative; current total portfolio value today is positive.
pub fn compute_xirr_pct(cashflows: &[(NaiveDate, f64)]) -> Option<f64> {
    if cashflows.len() < 2 {
        return None;
    }
    let has_neg = cashflows.iter().any(|(_, cf)| *cf < 0.0);
    let has_pos = cashflows.iter().any(|(_, cf)| *cf > 0.0);
    if !has_neg || !has_pos {
        return None;
    }
    let d0 = cashflows.iter().map(|(d, _)| *d).min()?;
    let d_max = cashflows.iter().map(|(d, _)| *d).max()?;
    if (d_max - d0).num_days() < 7 {
        return None;
    }

    let pairs: Vec<(f64, f64)> = cashflows
        .iter()
        .map(|(d, cf)| ((*d - d0).num_days() as f64 / 365.0, *cf))
        .collect();

    let npv = |rate: f64| -> f64 {
        pairs
            .iter()
            .map(|&(t, cf)| cf / (1.0 + rate).powf(t))
            .sum()
    };
    let dnpv = |rate: f64| -> f64 {
        pairs
            .iter()
            .map(|&(t, cf)| -t * cf / (1.0 + rate).powf(t + 1.0))
            .sum()
    };

    let mut rate = 0.12f64;
    for _ in 0..80 {
        let f = npv(rate);
        if f.abs() < 1e-6 {
            return (rate.is_finite() && rate > -0.99 && rate < 50.0)
                .then(|| (rate * 10000.0).round() / 100.0);
        }
        let df = dnpv(rate);
        if df.abs() < 1e-10 {
            break;
        }
        let next = (rate - f / df).clamp(-0.95, 25.0);
        if (next - rate).abs() < 1e-7 {
            rate = next;
            break;
        }
        rate = next;
    }

    (npv(rate).abs() < 1.0 && rate.is_finite() && rate > -0.99 && rate < 50.0)
        .then(|| (rate * 10000.0).round() / 100.0)
}

pub fn build_portfolio_snapshot(
    positions: &[Position],
    quotes: &HashMap<String, Quote>,
    fx_rates: &HashMap<String, f64>,
    display_currency: &str,
    alerts: &[PriceAlert],
    last_refresh: Option<String>,
) -> PortfolioSnapshot {
    let today = Utc::now().date_naive();
    let mut enriched = Vec::with_capacity(positions.len());
    let mut total_value_display = 0.0f64;
    let mut total_cost_display = 0.0f64;
    let mut daily_pnl_display = 0.0f64;
    let mut has_cached_data = false;

    let mut market_totals: HashMap<String, f64> = HashMap::new();
    let mut ccy_totals: HashMap<String, f64> = HashMap::new();
    let mut xirr_flows: Vec<(NaiveDate, f64)> = Vec::new();
    let mut estimated_total_tax_display = 0.0f64;

    for pos in positions {
        let sym = pos.full_symbol();
        let quote = quotes.get(&sym).cloned();
        if let Some(ref q) = quote {
            if q.is_cached {
                has_cached_data = true;
            }
        }

        let native_ccy = quote
            .as_ref()
            .map(|q| q.currency.as_str())
            .unwrap_or(pos.currency.as_str());
        let fx_rate = if native_ccy.eq_ignore_ascii_case(display_currency) {
            1.0
        } else {
            let key = format!("{}/{}", native_ccy.to_uppercase(), display_currency.to_uppercase());
            *fx_rates.get(&key).unwrap_or(&1.0)
        };

        let current_price = quote
            .as_ref()
            .map(|q| q.current_price)
            .unwrap_or(pos.avg_buy_price);
        let total_cost_native = pos.total_cost();
        let total_value_native = pos.quantity * current_price;
        let unrealized_pnl_native = total_value_native - total_cost_native;
        let unrealized_pnl_pct = if total_cost_native > 0.0 {
            (unrealized_pnl_native / total_cost_native) * 100.0
        } else {
            0.0
        };
        let day_change_native = quote
            .as_ref()
            .map(|q| q.day_change * pos.quantity)
            .unwrap_or(0.0);
        let day_change_pct = quote.as_ref().map(|q| q.day_change_pct).unwrap_or(0.0);

        let total_cost_d = total_cost_native * fx_rate;
        let total_value_d = total_value_native * fx_rate;
        let unrealized_pnl_d = unrealized_pnl_native * fx_rate;
        let day_change_d = day_change_native * fx_rate;

        let holding_days = pos
            .purchase_date
            .as_deref()
            .and_then(|s| NaiveDate::parse_from_str(s, "%Y-%m-%d").ok())
            .map(|d| {
                xirr_flows.push((d, -total_cost_d));
                (today - d).num_days().max(0)
            });

        let (tax_bracket, est_tax) =
            estimate_position_tax(&pos.exchange_suffix, unrealized_pnl_d, holding_days);
        estimated_total_tax_display += est_tax;

        total_cost_display += total_cost_d;
        total_value_display += total_value_d;
        daily_pnl_display += day_change_d;

        let mkt = pos.market_label().to_string();
        *market_totals.entry(mkt.clone()).or_insert(0.0) += total_value_d;
        *ccy_totals
            .entry(native_ccy.to_uppercase())
            .or_insert(0.0) += total_value_d;

        enriched.push(EnrichedPosition {
            position: pos.clone(),
            full_symbol: sym,
            market: mkt,
            quote,
            current_price,
            total_cost_native,
            total_value_native,
            unrealized_pnl_native,
            unrealized_pnl_pct,
            day_change_native,
            day_change_pct,
            fx_rate,
            total_cost_display: total_cost_d,
            total_value_display: total_value_d,
            unrealized_pnl_display: unrealized_pnl_d,
            day_change_display: day_change_d,
            weight_pct: 0.0,
            holding_days,
            tax_bracket,
            estimated_tax_display: est_tax,
        });
    }

    if total_value_display > 0.0 {
        for e in &mut enriched {
            e.weight_pct = (e.total_value_display / total_value_display) * 100.0;
        }
    }

    let total_pnl_display = total_value_display - total_cost_display;
    let total_pnl_pct = if total_cost_display > 0.0 {
        (total_pnl_display / total_cost_display) * 100.0
    } else {
        0.0
    };
    let prev_total_val = total_value_display - daily_pnl_display;
    let daily_pnl_pct = if prev_total_val > 0.0 {
        (daily_pnl_display / prev_total_val) * 100.0
    } else {
        0.0
    };

    let xirr_pct = if !xirr_flows.is_empty() && total_value_display > 0.0 {
        xirr_flows.push((today, total_value_display));
        compute_xirr_pct(&xirr_flows)
    } else {
        None
    };

    let make_slices = |map: HashMap<String, f64>| -> Vec<AllocationSlice> {
        let mut list: Vec<AllocationSlice> = map
            .into_iter()
            .map(|(label, value_display)| AllocationSlice {
                label,
                value_display,
                pct: if total_value_display > 0.0 {
                    (value_display / total_value_display) * 100.0
                } else {
                    0.0
                },
            })
            .collect();
        list.sort_by(|a, b| b.value_display.total_cmp(&a.value_display));
        list
    };

    // Check active alerts against latest quotes
    let mut triggered_alerts = Vec::new();
    for a in alerts {
        if !a.enabled {
            continue;
        }
        if let Some(q) = quotes.get(&a.symbol) {
            let hit = match a.condition.as_str() {
                "above" => q.current_price >= a.target_value,
                "below" => q.current_price <= a.target_value,
                "pct_drop" => q.day_change_pct <= -a.target_value.abs(),
                _ => false,
            };
            if hit {
                triggered_alerts.push(format!(
                    "{}: {} {:.2} (now {:.2} {}, {:+.2}%)",
                    a.symbol, a.condition, a.target_value, q.current_price, q.currency, q.day_change_pct
                ));
            }
        }
    }

    PortfolioSnapshot {
        display_currency: display_currency.to_uppercase(),
        positions: enriched,
        total_value_display,
        total_cost_display,
        total_pnl_display,
        total_pnl_pct,
        daily_pnl_display,
        daily_pnl_pct,
        xirr_pct,
        estimated_total_tax_display,
        has_cached_data,
        last_refresh,
        by_market: make_slices(market_totals),
        by_currency: make_slices(ccy_totals),
        market_hours: current_market_hours(),
        triggered_alerts,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn xirr_calculates_exact_annualized_return() {
        let d0 = NaiveDate::from_ymd_opt(2025, 1, 1).unwrap();
        let d1 = NaiveDate::from_ymd_opt(2026, 1, 1).unwrap();
        let rate = compute_xirr_pct(&[(d0, -1000.0), (d1, 1200.0)]).unwrap();
        assert!((rate - 20.0).abs() < 0.2, "Expected ~20%, got {rate}");
    }

    #[test]
    fn regional_tax_rules_match_india_us_and_singapore() {
        let (_, sg_tax) = estimate_position_tax(".SI", 5000.0, Some(100));
        assert_eq!(sg_tax, 0.0);
        let (_, in_stcg) = estimate_position_tax(".NS", 1000.0, Some(180));
        assert!((in_stcg - 200.0).abs() < 1e-6);
        let (_, in_ltcg) = estimate_position_tax(".NS", 1000.0, Some(400));
        assert!((in_ltcg - 125.0).abs() < 1e-6);
    }
}
