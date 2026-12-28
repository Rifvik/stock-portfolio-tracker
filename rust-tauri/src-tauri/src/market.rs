use crate::db::app_data_dir;
use crate::models::{ChartPoint, HistorySeries, Quote};
use chrono::{DateTime, Local};
use reqwest::Client;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::{HashMap, HashSet};
use std::fs;
use std::path::PathBuf;
use std::time::Duration;
use tokio::task::JoinSet;

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
struct DiskCache {
    #[serde(default)]
    quotes: HashMap<String, Quote>,
    #[serde(default)]
    fx: HashMap<String, f64>,
}

pub struct MarketClient {
    http: Client,
    cache_path: PathBuf,
}

impl MarketClient {
    pub fn new() -> Self {
        let http = Client::builder()
            .user_agent("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
            .timeout(Duration::from_secs(10))
            .build()
            .expect("Failed building HTTP client");
        Self {
            http,
            cache_path: app_data_dir().join("quotes_cache_v2.json"),
        }
    }

    fn load_cache(&self) -> DiskCache {
        fs::read_to_string(&self.cache_path)
            .ok()
            .and_then(|s| serde_json::from_str::<DiskCache>(&s).ok())
            .unwrap_or_default()
    }

    fn save_cache(&self, cache: &DiskCache) {
        if let Ok(json) = serde_json::to_string_pretty(cache) {
            let _ = fs::write(&self.cache_path, json);
        }
    }

    pub fn load_cached_quotes_and_fx(&self) -> (HashMap<String, Quote>, HashMap<String, f64>) {
        let mut c = self.load_cache();
        for q in c.quotes.values_mut() {
            q.is_cached = true;
        }
        (c.quotes, c.fx)
    }

    fn normalise_currency(raw: &str) -> String {
        match raw {
            "GBp" => "GBP".to_string(),
            other => other.trim().to_uppercase(),
        }
    }

    async fn fetch_chart_json(http: &Client, symbol: &str, range: &str, interval: &str) -> Option<Value> {
        let url = format!(
            "https://query1.finance.yahoo.com/v8/finance/chart/{}?range={}&interval={}&includePrePost=false",
            symbol, range, interval
        );
        let resp = http.get(&url).send().await.ok()?;
        if !resp.status().is_success() {
            return None;
        }
        resp.json::<Value>().await.ok()
    }

    fn parse_quote_from_chart(symbol: &str, v: &Value) -> Option<Quote> {
        let res = v.get("chart")?.get("result")?.as_array()?.first()?;
        let meta = res.get("meta")?;

        let closes: Vec<f64> = res
            .get("indicators")
            .and_then(|i| i.get("quote"))
            .and_then(|q| q.as_array())
            .and_then(|a| a.first())
            .and_then(|q0| q0.get("close"))
            .and_then(|c| c.as_array())
            .map(|arr| {
                arr.iter()
                    .filter_map(|x| x.as_f64())
                    .filter(|x| x.is_finite() && *x > 0.0)
                    .collect()
            })
            .unwrap_or_default();

        let current_price = meta
            .get("regularMarketPrice")
            .and_then(|x| x.as_f64())
            .filter(|x| x.is_finite() && *x > 0.0)
            .or_else(|| closes.last().copied())?;

        let prev_close = meta
            .get("chartPreviousClose")
            .or_else(|| meta.get("previousClose"))
            .and_then(|x| x.as_f64())
            .filter(|x| x.is_finite() && *x > 0.0)
            .or_else(|| {
                if closes.len() >= 2 {
                    Some(closes[closes.len() - 2])
                } else {
                    Some(current_price)
                }
            })
            .unwrap_or(current_price);

        // If range=1mo, chartPreviousClose is 1 month ago; prefer previous trading day's close!
        let day_prev = if closes.len() >= 2 {
            let last = *closes.last().unwrap();
            let second_last = closes[closes.len() - 2];
            if (last - current_price).abs() / current_price.max(1e-6) < 0.0005 {
                second_last
            } else {
                last
            }
        } else {
            prev_close
        };

        let day_change = current_price - day_prev;
        let day_change_pct = if day_prev > 0.0 {
            (day_change / day_prev) * 100.0
        } else {
            0.0
        };

        let currency = meta
            .get("currency")
            .and_then(|x| x.as_str())
            .map(Self::normalise_currency)
            .unwrap_or_else(|| "USD".to_string());

        let name = meta
            .get("shortName")
            .or_else(|| meta.get("longName"))
            .and_then(|x| x.as_str())
            .map(|s| s.to_string())
            .unwrap_or_else(|| symbol.to_string());

        let high_52 = meta.get("fiftyTwoWeekHigh").and_then(|x| x.as_f64());
        let low_52 = meta.get("fiftyTwoWeekLow").and_then(|x| x.as_f64());

        Some(Quote {
            symbol: symbol.to_string(),
            name,
            current_price,
            previous_close: day_prev,
            day_change,
            day_change_pct,
            currency,
            last_updated: Local::now().format("%Y-%m-%d %H:%M:%S").to_string(),
            is_cached: false,
            sparkline: closes,
            fifty_two_week_high: high_52,
            fifty_two_week_low: low_52,
        })
    }

    pub async fn validate_ticker(&self, symbol: &str) -> (bool, String, String, Option<f64>) {
        let sym = symbol.trim().to_uppercase();
        if sym.is_empty() {
            return (false, String::new(), "USD".to_string(), None);
        }
        if let Some(json) = Self::fetch_chart_json(&self.http, &sym, "5d", "1d").await {
            if let Some(q) = Self::parse_quote_from_chart(&sym, &json) {
                return (true, q.name, q.currency, Some(q.current_price));
            }
        }
        (false, String::new(), "USD".to_string(), None)
    }

    /// Concurrently fetch quotes for all symbols + all required FX pairs in parallel!
    pub async fn refresh_all(
        &self,
        symbols: &[String],
        currencies: &[String],
        display_currency: &str,
    ) -> (HashMap<String, Quote>, HashMap<String, f64>) {
        let mut cache = self.load_cache();
        let unique_syms: Vec<String> = symbols
            .iter()
            .cloned()
            .collect::<HashSet<_>>()
            .into_iter()
            .collect();

        // 1. Concurrent quote fetches (1mo daily gives live price + 22-day sparkline!)
        let mut q_set: JoinSet<(String, Option<Quote>)> = JoinSet::new();
        for sym in unique_syms.clone() {
            let http = self.http.clone();
            q_set.spawn(async move {
                let quote = Self::fetch_chart_json(&http, &sym, "1mo", "1d")
                    .await
                    .and_then(|v| Self::parse_quote_from_chart(&sym, &v));
                (sym, quote)
            });
        }

        // 2. Concurrent FX fetches
        let disp = display_currency.to_uppercase();
        let mut fx_pairs: HashSet<(String, String)> = HashSet::new();
        for c in currencies {
            let cu = c.to_uppercase();
            if cu != disp {
                fx_pairs.insert((cu, disp.clone()));
            }
        }

        let mut fx_set: JoinSet<(String, Option<f64>)> = JoinSet::new();
        for (from_c, to_c) in fx_pairs {
            let http = self.http.clone();
            fx_set.spawn(async move {
                let key = format!("{from_c}/{to_c}");
                let direct_sym = format!("{from_c}{to_c}=X");
                if let Some(v) = Self::fetch_chart_json(&http, &direct_sym, "5d", "1d").await {
                    if let Some(q) = Self::parse_quote_from_chart(&direct_sym, &v) {
                        return (key, Some(q.current_price));
                    }
                }
                let rev_sym = format!("{to_c}{from_c}=X");
                if let Some(v) = Self::fetch_chart_json(&http, &rev_sym, "5d", "1d").await {
                    if let Some(q) = Self::parse_quote_from_chart(&rev_sym, &v) {
                        if q.current_price > 0.0 {
                            return (key, Some(1.0 / q.current_price));
                        }
                    }
                }
                (key, None)
            });
        }

        let mut quotes = HashMap::new();
        while let Some(res) = q_set.join_next().await {
            if let Ok((sym, opt_q)) = res {
                if let Some(q) = opt_q {
                    cache.quotes.insert(sym.clone(), q.clone());
                    quotes.insert(sym, q);
                } else if let Some(mut cached) = cache.quotes.get(&sym).cloned() {
                    cached.is_cached = true;
                    quotes.insert(sym, cached);
                }
            }
        }

        // Also check any quote-reported currencies that differ from position.currency
        let mut extra_fx: HashSet<(String, String)> = HashSet::new();
        for q in quotes.values() {
            let cu = q.currency.to_uppercase();
            if cu != disp {
                let key = format!("{cu}/{disp}");
                if !cache.fx.contains_key(&key) {
                    extra_fx.insert((cu, disp.clone()));
                }
            }
        }
        for (from_c, to_c) in extra_fx {
            let http = self.http.clone();
            fx_set.spawn(async move {
                let key = format!("{from_c}/{to_c}");
                let sym = format!("{from_c}{to_c}=X");
                let rate = Self::fetch_chart_json(&http, &sym, "5d", "1d")
                    .await
                    .and_then(|v| Self::parse_quote_from_chart(&sym, &v))
                    .map(|q| q.current_price);
                (key, rate)
            });
        }

        let mut fx_rates = cache.fx.clone();
        while let Some(res) = fx_set.join_next().await {
            if let Ok((key, Some(rate))) = res {
                cache.fx.insert(key.clone(), rate);
                fx_rates.insert(key, rate);
            }
        }

        self.save_cache(&cache);
        (quotes, fx_rates)
    }

    pub async fn fetch_history_series(
        &self,
        symbol: &str,
        range: &str,
        benchmark_symbol: Option<&str>,
    ) -> Result<HistorySeries, String> {
        let interval = match range {
            "5d" => "60m",
            "1mo" | "3mo" | "6mo" | "1y" => "1d",
            "5y" => "1wk",
            _ => "1d",
        };
        let main_json = Self::fetch_chart_json(&self.http, symbol, range, interval)
            .await
            .ok_or_else(|| format!("Failed to fetch chart history for {symbol}"))?;

        let (name, currency, points) = Self::extract_series(&main_json, symbol)?;

        let benchmark_points = if let Some(bench) = benchmark_symbol {
            if let Some(bjson) = Self::fetch_chart_json(&self.http, bench, range, interval).await {
                Self::extract_series(&bjson, bench)
                    .map(|(_, _, pts)| pts)
                    .unwrap_or_default()
            } else {
                Vec::new()
            }
        } else {
            Vec::new()
        };

        Ok(HistorySeries {
            symbol: symbol.to_string(),
            name,
            currency,
            points,
            benchmark_symbol: benchmark_symbol.map(|s| s.to_string()),
            benchmark_points,
        })
    }

    fn extract_series(v: &Value, symbol: &str) -> Result<(String, String, Vec<ChartPoint>), String> {
        let res = v
            .get("chart")
            .and_then(|c| c.get("result"))
            .and_then(|r| r.as_array())
            .and_then(|a| a.first())
            .ok_or_else(|| format!("Malformed chart payload for {symbol}"))?;

        let meta = res.get("meta");
        let name = meta
            .and_then(|m| m.get("shortName").or_else(|| m.get("longName")))
            .and_then(|x| x.as_str())
            .unwrap_or(symbol)
            .to_string();
        let currency = meta
            .and_then(|m| m.get("currency"))
            .and_then(|x| x.as_str())
            .map(Self::normalise_currency)
            .unwrap_or_else(|| "USD".to_string());

        let timestamps = res
            .get("timestamp")
            .and_then(|t| t.as_array())
            .cloned()
            .unwrap_or_default();
        let closes = res
            .get("indicators")
            .and_then(|i| i.get("quote"))
            .and_then(|q| q.as_array())
            .and_then(|a| a.first())
            .and_then(|q0| q0.get("close"))
            .and_then(|c| c.as_array())
            .cloned()
            .unwrap_or_default();

        let mut points = Vec::new();
        for (ts_v, cl_v) in timestamps.iter().zip(closes.iter()) {
            if let (Some(ts), Some(cl)) = (ts_v.as_i64(), cl_v.as_f64()) {
                if cl.is_finite() && cl > 0.0 {
                    let date = DateTime::from_timestamp(ts, 0)
                        .map(|d| d.format("%Y-%m-%d").to_string())
                        .unwrap_or_default();
                    points.push(ChartPoint { date, close: cl });
                }
            }
        }
        Ok((name, currency, points))
    }
}

impl Default for MarketClient {
    fn default() -> Self {
        Self::new()
    }
}
