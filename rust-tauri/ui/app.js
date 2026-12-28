const { invoke } = window.__TAURI__.core;
const { listen } = window.__TAURI__.event;

const CCY_SYM = { USD: "$", INR: "₹", SGD: "S$", EUR: "€", GBP: "£" };

const state = {
  snapshot: null,
  alerts: [],
  settings: { display_currency: "USD", auto_refresh_secs: 60, minimize_to_tray: true },
  editingId: null,
  activeChartSymbol: null,
  pendingImport: null,
};

const $ = (id) => document.getElementById(id);

function fmtMoney(val, ccy = "USD") {
  const sym = CCY_SYM[ccy] || `${ccy} `;
  const abs = Math.abs(val || 0);
  const sign = val < 0 ? "-" : "";
  return `${sign}${sym}${abs.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function fmtSigned(val, ccy = "USD") {
  const prefix = val >= 0 ? "+" : "";
  return prefix + fmtMoney(val, ccy);
}

function makeSparklineSvg(points, isPos) {
  if (!points || points.length < 2) return `<span class="muted">—</span>`;
  const w = 74, h = 24;
  const min = Math.min(...points);
  const max = Math.max(...points);
  const span = max - min || 1;
  const coords = points
    .map((p, i) => {
      const x = (i / (points.length - 1)) * (w - 4) + 2;
      const y = h - 3 - ((p - min) / span) * (h - 6);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  const color = isPos ? "#00d97e" : "#ff4d6d";
  return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}"><polyline fill="none" stroke="${color}" stroke-width="1.8" points="${coords}" /></svg>`;
}

function renderSnapshot(snap) {
  state.snapshot = snap;
  const ccy = snap.display_currency || "USD";
  $("sel-ccy").value = ccy;

  // Market hours
  const mh = $("market-hours");
  mh.innerHTML = "";
  for (const m of snap.market_hours || []) {
    const el = document.createElement("span");
    el.className = "mkt-pill" + (m.is_open ? " open" : "");
    el.textContent = `${m.code}: ${m.detail}`;
    el.title = m.name;
    mh.appendChild(el);
  }

  // Triggered alerts banner
  const banner = $("alert-banner");
  if (snap.triggered_alerts && snap.triggered_alerts.length) {
    banner.innerHTML = `🔔 <strong>Price Alerts Triggered:</strong> ${snap.triggered_alerts.join(" &nbsp;|&nbsp; ")}`;
    banner.classList.remove("hidden");
  } else {
    banner.classList.add("hidden");
  }

  // KPI strip
  $("kpi-value").textContent = fmtMoney(snap.total_value_display, ccy);
  $("kpi-count").textContent = `${snap.positions.length} position${snap.positions.length === 1 ? "" : "s"}`;
  $("kpi-cost").textContent = fmtMoney(snap.total_cost_display, ccy);
  $("kpi-cache-tag").textContent = snap.has_cached_data
    ? "Offline Cached Quotes"
    : snap.last_refresh
    ? `Updated ${snap.last_refresh}`
    : "Ready";
  $("refresh-status").textContent = snap.last_refresh
    ? `US · NSE/BSE · SGX · Last sync ${snap.last_refresh}`
    : "US · India (NSE/BSE) · Singapore (SGX)";

  const pnlEl = $("kpi-pnl");
  pnlEl.textContent = fmtSigned(snap.total_pnl_display, ccy);
  pnlEl.className = snap.total_pnl_display >= 0 ? "pos" : "neg";
  $("kpi-pnl-pct").textContent = `${snap.total_pnl_pct >= 0 ? "+" : ""}${snap.total_pnl_pct.toFixed(2)}%`;

  const dayEl = $("kpi-day");
  dayEl.textContent = fmtSigned(snap.daily_pnl_display, ccy);
  dayEl.className = snap.daily_pnl_display >= 0 ? "pos" : "neg";
  $("kpi-day-pct").textContent = `${snap.daily_pnl_pct >= 0 ? "+" : ""}${snap.daily_pnl_pct.toFixed(2)}%`;

  const xirrEl = $("kpi-xirr");
  if (snap.xirr_pct != null) {
    xirrEl.textContent = `${snap.xirr_pct >= 0 ? "+" : ""}${snap.xirr_pct.toFixed(2)}%`;
    xirrEl.className = snap.xirr_pct >= 0 ? "pos" : "neg";
  } else {
    xirrEl.textContent = "—";
    xirrEl.className = "";
  }
  $("kpi-tax").textContent = fmtMoney(snap.estimated_total_tax_display, ccy);

  renderHoldingsTable();
  renderAnalytics();
}

function renderHoldingsTable() {
  const snap = state.snapshot;
  if (!snap) return;
  const q = ($("inp-search").value || "").trim().toLowerCase();
  const sortBy = $("sel-sort").value;
  const ccy = snap.display_currency;

  let list = [...snap.positions].filter((e) => {
    if (!q) return true;
    const name = e.quote?.name || "";
    return (
      e.full_symbol.toLowerCase().includes(q) ||
      name.toLowerCase().includes(q) ||
      e.market.toLowerCase().includes(q) ||
      (e.position.notes || "").toLowerCase().includes(q)
    );
  });

  list.sort((a, b) => {
    if (sortBy === "pnl_pct") return b.unrealized_pnl_pct - a.unrealized_pnl_pct;
    if (sortBy === "day_pct") return b.day_change_pct - a.day_change_pct;
    if (sortBy === "ticker") return a.full_symbol.localeCompare(b.full_symbol);
    return b.total_value_display - a.total_value_display;
  });

  const tbody = $("holdings-tbody");
  tbody.innerHTML = "";
  if (!list.length) {
    tbody.innerHTML = `<tr><td colspan="10" class="muted">No positions yet. Click "+ Add Position" or "Import" CSV/Excel to get started.</td></tr>`;
    return;
  }

  for (const e of list) {
    const tr = document.createElement("tr");
    const natCcy = e.quote?.currency || e.position.currency;
    const spark = makeSparklineSvg(e.quote?.sparkline, e.unrealized_pnl_native >= 0);
    const dayCls = e.day_change_pct >= 0 ? "pos" : "neg";
    const pnlCls = e.unrealized_pnl_display >= 0 ? "pos" : "neg";
    const company = e.quote?.name && e.quote.name !== e.full_symbol ? e.quote.name : e.position.notes || "";

    tr.innerHTML = `
      <td>
        <strong>${e.full_symbol}</strong><span class="mkt-tag">${e.market}</span>
        <div class="muted">${company}</div>
      </td>
      <td>${e.position.quantity}</td>
      <td>${fmtMoney(e.position.avg_buy_price, natCcy)}</td>
      <td><strong>${fmtMoney(e.current_price, natCcy)}</strong></td>
      <td>${spark}</td>
      <td class="${dayCls}">${e.day_change_pct >= 0 ? "+" : ""}${e.day_change_pct.toFixed(2)}%</td>
      <td><strong>${fmtMoney(e.total_value_display, ccy)}</strong></td>
      <td class="${pnlCls}">
        <strong>${fmtSigned(e.unrealized_pnl_display, ccy)}</strong>
        <div style="font-size:11px">${e.unrealized_pnl_pct >= 0 ? "+" : ""}${e.unrealized_pnl_pct.toFixed(2)}%</div>
      </td>
      <td>${e.weight_pct.toFixed(1)}%</td>
      <td>
        <div class="btn-row">
          <button class="btn btn-sm" data-edit="${e.position.id}">Edit</button>
          <button class="btn btn-sm btn-danger" data-del="${e.position.id}">✕</button>
        </div>
      </td>
    `;

    tr.addEventListener("click", (ev) => {
      if (ev.target.closest("button")) return;
      openHistoryChart(e.full_symbol);
    });
    tr.querySelector("[data-edit]").addEventListener("click", () => openPositionModal(e.position));
    tr.querySelector("[data-del]").addEventListener("click", async () => {
      const updated = await invoke("remove_position", { id: e.position.id });
      renderSnapshot(updated);
    });
    tbody.appendChild(tr);
  }
}

function renderAnalytics() {
  const snap = state.snapshot;
  if (!snap) return;
  const ccy = snap.display_currency;

  const renderSlices = (elId, slices) => {
    const el = $(elId);
    el.innerHTML = "";
    if (!slices.length) {
      el.innerHTML = `<span class="muted">Add positions to view allocation.</span>`;
      return;
    }
    for (const s of slices) {
      const row = document.createElement("div");
      row.className = "alloc-row";
      row.innerHTML = `
        <div class="alloc-label">
          <strong>${s.label}</strong>
          <span>${fmtMoney(s.value_display, ccy)} (${s.pct.toFixed(1)}%)</span>
        </div>
        <div class="alloc-track"><div class="alloc-fill" style="width:${Math.min(100, s.pct)}%"></div></div>
      `;
      el.appendChild(row);
    }
  };

  renderSlices("alloc-market", snap.by_market || []);
  renderSlices("alloc-ccy", snap.by_currency || []);

  const taxBody = $("tax-tbody");
  taxBody.innerHTML = "";
  for (const e of snap.positions) {
    const tr = document.createElement("tr");
    const gainCls = e.unrealized_pnl_display >= 0 ? "pos" : "neg";
    tr.innerHTML = `
      <td><strong>${e.full_symbol}</strong></td>
      <td>${e.market}</td>
      <td>${e.holding_days != null ? `${e.holding_days} d` : "No date"}</td>
      <td class="${gainCls}">${fmtSigned(e.unrealized_pnl_display, ccy)}</td>
      <td>${e.tax_bracket}</td>
      <td><strong>${fmtMoney(e.estimated_tax_display, ccy)}</strong></td>
    `;
    taxBody.appendChild(tr);
  }
}

async function openHistoryChart(symbol) {
  state.activeChartSymbol = symbol;
  $("chart-drawer").classList.remove("hidden");
  $("chart-title").textContent = `${symbol} — Historical Performance`;
  $("chart-sub").textContent = "Loading Yahoo Finance series…";
  await refreshHistoryChart();
}

async function refreshHistoryChart() {
  if (!state.activeChartSymbol) return;
  const range = $("sel-chart-range").value;
  const benchmark = $("sel-benchmark").value || null;
  try {
    const series = await invoke("get_symbol_history", {
      symbol: state.activeChartSymbol,
      range,
      benchmark,
    });
    drawHistoryChart(series);
  } catch (e) {
    $("chart-sub").textContent = `Chart unavailable: ${e}`;
  }
}

function drawHistoryChart(series) {
  const canvas = $("history-canvas");
  const ctx = canvas.getContext("2d");
  const W = canvas.width, H = canvas.height;
  ctx.clearRect(0, 0, W, H);

  const pts = series.points || [];
  if (pts.length < 2) {
    $("chart-sub").textContent = "Not enough data points to render chart.";
    return;
  }

  const base0 = pts[0].close;
  const normMain = pts.map((p) => ((p.close - base0) / base0) * 100);

  const benchPts = series.benchmark_points || [];
  const normBench =
    benchPts.length >= 2
      ? benchPts.map((p) => ((p.close - benchPts[0].close) / benchPts[0].close) * 100)
      : [];

  const allVals = [...normMain, ...normBench];
  const minV = Math.min(...allVals, 0) - 1;
  const maxV = Math.max(...allVals, 0) + 1;
  const span = Math.max(1, maxV - minV);

  const yOf = (v) => H - 24 - ((v - minV) / span) * (H - 42);

  // Zero line
  const y0 = yOf(0);
  ctx.strokeStyle = "rgba(136, 158, 194, 0.3)";
  ctx.setLineDash([4, 4]);
  ctx.beginPath();
  ctx.moveTo(48, y0);
  ctx.lineTo(W - 16, y0);
  ctx.stroke();
  ctx.setLineDash([]);

  const plotLine = (arr, color, fill) => {
    if (arr.length < 2) return;
    ctx.save();
    ctx.strokeStyle = color;
    ctx.lineWidth = 2.2;
    ctx.beginPath();
    arr.forEach((v, i) => {
      const x = 48 + (i / (arr.length - 1)) * (W - 64);
      const y = yOf(v);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();
    if (fill) {
      ctx.lineTo(W - 16, H - 24);
      ctx.lineTo(48, H - 24);
      ctx.closePath();
      ctx.fillStyle = fill;
      ctx.fill();
    }
    ctx.restore();
  };

  if (normBench.length >= 2) {
    plotLine(normBench, "#ffb300", null);
  }
  const finalRet = normMain[normMain.length - 1];
  plotLine(
    normMain,
    finalRet >= 0 ? "#00d97e" : "#ff4d6d",
    finalRet >= 0 ? "rgba(0, 217, 126, 0.12)" : "rgba(255, 77, 109, 0.12)"
  );

  // Labels
  ctx.fillStyle = "#889ec2";
  ctx.font = "11px Segoe UI, sans-serif";
  ctx.fillText(`${maxV.toFixed(1)}%`, 6, 18);
  ctx.fillText(`0%`, 16, y0 + 4);
  ctx.fillText(`${minV.toFixed(1)}%`, 6, H - 22);
  ctx.fillText(pts[0].date, 48, H - 6);
  ctx.fillText(pts[pts.length - 1].date, W - 82, H - 6);

  const benchTxt =
    normBench.length >= 2
      ? ` · ${series.benchmark_symbol}: ${normBench[normBench.length - 1] >= 0 ? "+" : ""}${normBench[normBench.length - 1].toFixed(2)}%`
      : "";
  $("chart-title").textContent = `${series.symbol} (${series.name})`;
  $("chart-sub").textContent = `${series.symbol}: ${finalRet >= 0 ? "+" : ""}${finalRet.toFixed(2)}%${benchTxt}`;
}

function renderAlerts() {
  const list = $("alerts-list");
  list.innerHTML = "";
  if (!state.alerts.length) {
    list.innerHTML = `<span class="muted">No price alerts configured yet.</span>`;
    return;
  }
  for (const a of state.alerts) {
    const row = document.createElement("div");
    row.className = "alert-item";
    row.innerHTML = `
      <div>
        <strong>${a.symbol}</strong> — ${a.condition} <strong>${a.target_value}</strong>
        <div class="muted">${a.note || "Active monitor"}</div>
      </div>
      <div class="btn-row">
        <label class="toggle"><input type="checkbox" ${a.enabled ? "checked" : ""} /><span>On</span></label>
        <button class="btn btn-sm btn-danger">✕</button>
      </div>
    `;
    row.querySelector("input").addEventListener("change", async (ev) => {
      state.alerts = await invoke("toggle_price_alert", { id: a.id, enabled: ev.target.checked });
      renderAlerts();
    });
    row.querySelector("button").addEventListener("click", async () => {
      state.alerts = await invoke("remove_price_alert", { id: a.id });
      renderAlerts();
    });
    list.appendChild(row);
  }
}

function openPositionModal(pos = null) {
  state.editingId = pos ? pos.id : null;
  $("modal-title").textContent = pos ? `Edit ${pos.ticker}${pos.exchange_suffix}` : "Add Position";
  $("m-market").value = pos ? pos.exchange_suffix : "";
  $("m-ticker").value = pos ? pos.ticker : "";
  $("m-qty").value = pos ? pos.quantity : "";
  $("m-price").value = pos ? pos.avg_buy_price : "";
  $("m-ccy").value = pos ? pos.currency : "USD";
  $("m-date").value = pos?.purchase_date || "";
  $("m-notes").value = pos?.notes || "";
  $("m-validate-msg").textContent = "";
  $("pos-modal").classList.remove("hidden");
}

function closePositionModal() {
  $("pos-modal").classList.add("hidden");
}

async function runImportFlow() {
  const preview = await invoke("pick_and_parse_import");
  if (!preview) return;
  state.pendingImport = preview;
  const area = $("import-preview-area");
  if (!preview.positions.length) {
    area.innerHTML = `<div class="neg">No valid rows found: ${preview.errors.join("; ")}</div>`;
    return;
  }
  area.innerHTML = `
    <div style="margin-bottom:8px">
      <strong>Parsed ${preview.positions.length} positions</strong> from <code>${preview.source_file}</code>
      ${preview.errors.length ? `<div class="neg">${preview.errors.length} skipped row(s)</div>` : ""}
    </div>
    <button class="btn btn-primary btn-sm" id="btn-confirm-imp">Confirm Import (${preview.positions.length} rows)</button>
  `;
  $("btn-confirm-imp").addEventListener("click", async () => {
    const snap = await invoke("confirm_import_positions", { positions: preview.positions });
    renderSnapshot(snap);
    area.innerHTML = `<span class="pos">✅ Imported ${preview.positions.length} positions and refreshed live quotes!</span>`;
  });
}

function bindEvents() {
  // Tabs
  document.querySelectorAll(".tab").forEach((t) => {
    t.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((x) => x.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((x) => x.classList.remove("active"));
      t.classList.add("active");
      $("tab-" + t.dataset.tab).classList.add("active");
    });
  });

  $("inp-search").addEventListener("input", renderHoldingsTable);
  $("sel-sort").addEventListener("change", renderHoldingsTable);

  $("btn-refresh").addEventListener("click", async () => {
    $("btn-refresh").textContent = "↻ Syncing…";
    try {
      const snap = await invoke("refresh_quotes");
      renderSnapshot(snap);
    } finally {
      $("btn-refresh").textContent = "↻ Refresh";
    }
  });

  $("sel-ccy").addEventListener("change", async (e) => {
    state.settings.display_currency = e.target.value;
    const snap = await invoke("update_app_settings", { settings: state.settings });
    renderSnapshot(snap);
  });

  $("sel-auto-refresh").addEventListener("change", async (e) => {
    state.settings.auto_refresh_secs = parseInt(e.target.value, 10) || 0;
    await invoke("update_app_settings", { settings: state.settings });
  });

  $("chk-min-tray").addEventListener("change", async (e) => {
    state.settings.minimize_to_tray = e.target.checked;
    await invoke("update_app_settings", { settings: state.settings });
  });

  $("btn-add-pos").addEventListener("click", () => openPositionModal(null));
  $("btn-modal-close").addEventListener("click", closePositionModal);
  $("btn-modal-cancel").addEventListener("click", closePositionModal);

  $("m-market").addEventListener("change", (e) => {
    const suf = e.target.value;
    if (suf === ".NS" || suf === ".BO") $("m-ccy").value = "INR";
    else if (suf === ".SI") $("m-ccy").value = "SGD";
    else if (suf === ".L") $("m-ccy").value = "GBP";
    else $("m-ccy").value = "USD";
  });

  $("btn-validate").addEventListener("click", async () => {
    const sym = ($("m-ticker").value.trim().toUpperCase()) + $("m-market").value;
    if (!sym) return;
    $("m-validate-msg").textContent = `Checking ${sym}…`;
    const res = await invoke("validate_ticker", { symbol: sym });
    if (res.valid) {
      $("m-ccy").value = res.currency;
      $("m-validate-msg").innerHTML = `<span class="pos">✅ ${res.name} — Live: ${fmtMoney(res.price, res.currency)}</span>`;
    } else {
      $("m-validate-msg").innerHTML = `<span class="neg">❌ Could not verify ticker ${sym} on Yahoo Finance.</span>`;
    }
  });

  $("btn-modal-save").addEventListener("click", async () => {
    const ticker = $("m-ticker").value.trim().toUpperCase();
    const quantity = parseFloat($("m-qty").value);
    const avg_buy_price = parseFloat($("m-price").value);
    if (!ticker || !(quantity > 0) || !(avg_buy_price > 0)) {
      $("m-validate-msg").innerHTML = `<span class="neg">Enter a valid ticker, quantity, and buy price.</span>`;
      return;
    }
    const position = {
      id: state.editingId,
      ticker,
      exchange_suffix: $("m-market").value,
      quantity,
      avg_buy_price,
      currency: $("m-ccy").value,
      purchase_date: $("m-date").value || null,
      notes: $("m-notes").value.trim(),
    };
    closePositionModal();
    const snap = await invoke("save_position_and_refresh", { position });
    renderSnapshot(snap);
  });

  $("btn-import").addEventListener("click", () => {
    document.querySelector('[data-tab="settings"]').click();
    runImportFlow();
  });
  $("btn-pick-import").addEventListener("click", runImportFlow);
  $("btn-export").addEventListener("click", async () => {
    const saved = await invoke("export_portfolio_csv_dialog");
    if (saved) $("refresh-status").textContent = `Exported CSV → ${saved}`;
  });

  $("sel-chart-range").addEventListener("change", refreshHistoryChart);
  $("sel-benchmark").addEventListener("change", refreshHistoryChart);
  $("btn-close-chart").addEventListener("click", () => $("chart-drawer").classList.add("hidden"));

  $("btn-add-alert").addEventListener("click", async () => {
    const symbol = $("al-symbol").value.trim().toUpperCase();
    const target_value = parseFloat($("al-target").value);
    if (!symbol || !(target_value > 0)) return;
    state.alerts = await invoke("create_price_alert", {
      alert: {
        id: null,
        symbol,
        condition: $("al-cond").value,
        target_value,
        enabled: true,
        triggered: false,
        note: $("al-note").value.trim(),
      },
    });
    $("al-symbol").value = "";
    $("al-target").value = "";
    $("al-note").value = "";
    renderAlerts();
  });
}

async function init() {
  const boot = await invoke("get_bootstrap");
  state.settings = boot.settings;
  state.alerts = boot.alerts || [];
  $("sel-auto-refresh").value = String(boot.settings.auto_refresh_secs);
  $("chk-min-tray").checked = boot.settings.minimize_to_tray;

  renderSnapshot(boot.snapshot);
  renderAlerts();
  bindEvents();

  await listen("portfolio-updated", (ev) => renderSnapshot(ev.payload));

  // Kick off an immediate non-blocking live refresh if there are positions
  if (boot.snapshot.positions.length > 0) {
    invoke("refresh_quotes").then(renderSnapshot).catch(() => {});
  }
}

window.addEventListener("DOMContentLoaded", init);
