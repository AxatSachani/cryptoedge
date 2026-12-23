import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

type Trade = {
  id?: number;
  title: string;
  symbol: string;
  direction: "LONG" | "SHORT";
  leverage: number;
  quantity: number;
  entry_price: number;
  commission_rate: number;
  funding_rate: number;
  funding_periods: number;
  stop_losses: number[];
  targets: number[];
  include_entry_fee: boolean;
  include_exit_fee: boolean;
  include_funding: boolean;
  notes?: string | null;
  usdt_inr_rate?: number | null;
  exchange?: string;
  margin_mode?: "isolated" | "cross";
  risk_amount?: number | null;
  status?: "OPEN" | "CLOSED" | "CANCELLED";
  actual_exit_price?: number | null;
  realized_pnl?: number | null;
};
type Fx = { rate: number; quote: string; source: string; fetched_at: string };
type Market = { last: number | null; mark: number | null; funding_rate: number | null };
type PositionSize = { quantity: number; notional: number; margin: number; stop_distance_pct: number };
type Analysis = {
  notional: number;
  margin: number;
  entry_fee: number;
  funding: number;
  risk: number | null;
  risk_pct_margin: number | null;
  break_even: number | null;
  liquidation_estimate: number;
  usdt_inr_rate: number | null;
  scenarios: {
    label: string;
    exit: number;
    gross: number;
    commission: number;
    funding: number;
    net: number;
    pnl_pct_notional: number;
    roi_pct_margin: number;
    rr: number | null;
  }[];
};
const empty: Trade = {
  title: "",
  symbol: "BTC/USDT",
  direction: "LONG",
  leverage: 10,
  quantity: 0.01,
  entry_price: 100000,
  commission_rate: 0.04,
  funding_rate: 0.01,
  funding_periods: 1,
  stop_losses: [99000],
  targets: [102000, 105000],
  include_entry_fee: true,
  include_exit_fee: true,
  include_funding: true,
  notes: "",
  exchange: "manual",
  margin_mode: "isolated",
  risk_amount: null,
  status: "OPEN",
  actual_exit_price: null,
  realized_pnl: null,
};
const money = (x: number | undefined | null) =>
  x == null || !Number.isFinite(x)
    ? "—"
    : x.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const api = async (path: string, opt?: RequestInit): Promise<unknown> => {
  const token = localStorage.getItem("cryptoedge_token");
  const headers = {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(opt?.headers || {}),
  };
  let r: Response;
  try {
    r = await fetch(path, { headers, ...opt });
  } catch {
    throw new Error("The API is unavailable. Check your connection and try again.");
  }
  if (r.status === 401 && token) {
    localStorage.removeItem("cryptoedge_token");
    window.location.reload();
  }
  if (!r.ok) {
    let message = `Request failed (${r.status}).`;
    try {
      const body = await r.json();
      if (typeof body.detail === "string") message = body.detail;
      else if (Array.isArray(body.detail))
        message =
          body.detail
            .map((item: { msg?: string }) => item.msg)
            .filter(Boolean)
            .join("; ") || message;
    } catch {
      /* Use the status-based message when there is no JSON error body. */
    }
    throw new Error(message);
  }
  return r.status === 204 ? null : r.json();
};
const messageOf = (error: unknown, fallback: string) => (error instanceof Error ? error.message : fallback);
function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
    </label>
  );
}
function Num({ value, onChange }: { value: number; onChange: (n: number) => void }) {
  return <input type="number" step="any" value={value} onChange={(e) => onChange(Number(e.target.value))} />;
}
function Levels({
  values,
  onChange,
  label,
}: {
  values: number[];
  onChange: (x: number[]) => void;
  label: string;
}) {
  return (
    <div className="levels">
      <div className="section-title">
        {label}
        <button className="small" onClick={() => onChange([...values, 0])}>
          + Add
        </button>
      </div>
      {values.map((v, i) => (
        <div className="level" key={i}>
          <Num value={v} onChange={(n) => onChange(values.map((x, j) => (j === i ? n : x)))} />
          <button className="icon" onClick={() => onChange(values.filter((_, j) => j !== i))}>
            ×
          </button>
        </div>
      ))}
    </div>
  );
}
function Auth() {
  const [mode, setMode] = useState<"login" | "register">("login"),
    [email, setEmail] = useState(""),
    [password, setPassword] = useState(""),
    [error, setError] = useState("");
  const submit = async () => {
    try {
      const r = (await api(`/api/auth/${mode}`, {
        method: "POST",
        body: JSON.stringify({ email, password }),
      })) as { access_token: string };
      localStorage.setItem("cryptoedge_token", r.access_token);
      window.location.reload();
    } catch (e) {
      setError(messageOf(e, "Authentication failed."));
    }
  };
  return (
    <div className="auth">
      <div className="auth-card">
        <div className="logo">₿</div>
        <h1>CryptoEdge</h1>
        <p>Private trading risk workspace</p>
        {error && <div className="error">{error}</div>}
        <Field label="Email">
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
          />
        </Field>
        <Field label="Password">
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Minimum 8 characters"
          />
        </Field>
        <button className="primary" onClick={submit}>
          {mode === "login" ? "Sign in" : "Create account"}
        </button>
        <button className="link" onClick={() => setMode(mode === "login" ? "register" : "login")}>
          {mode === "login" ? "Create a new account" : "Already have an account? Sign in"}
        </button>
      </div>
    </div>
  );
}
// Signed out: the sign-in form. Signed in: the app. (Hooks can't follow an early return.)
function Root() {
  return localStorage.getItem("cryptoedge_token") ? <App /> : <Auth />;
}

function App() {
  const [trade, setTrade] = useState<Trade>(empty),
    [trades, setTrades] = useState<Trade[]>([]),
    [analysis, setAnalysis] = useState<Analysis | null>(null),
    [fx, setFx] = useState<Fx | null>(null),
    [editing, setEditing] = useState<number | null>(null),
    [tab, setTab] = useState<"calculator" | "journal">("calculator"),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [market, setMarket] = useState<Market | null>(null),
    [riskInput, setRiskInput] = useState(1000),
    [sizeResult, setSizeResult] = useState<PositionSize | null>(null);
  const load = async () => {
    const [tradeResult, fxResult] = await Promise.allSettled([api("/api/trades"), api("/api/fx/latest")]);
    if (tradeResult.status === "fulfilled") setTrades(tradeResult.value as Trade[]);
    else setError(messageOf(tradeResult.reason, "Could not load trades."));
    if (fxResult.status === "fulfilled") setFx(fxResult.value as Fx);
    else {
      setFx(null);
      setError(
        (current) =>
          current || "The USDT exchange rate is temporarily unavailable; the trade journal still works.",
      );
    }
  };
  useEffect(() => {
    load();
  }, []);
  const set = <K extends keyof Trade>(k: K, v: Trade[K]) => setTrade((t) => ({ ...t, [k]: v }));
  const calculate = async () => {
    setBusy(true);
    try {
      if (trade.entry_price <= 0 || trade.quantity <= 0 || trade.leverage <= 0) {
        setAnalysis(null);
        return;
      }
      // client-side analysis mirrors API enough for instant UI; authoritative analysis comes after save.
      const notional = trade.entry_price * trade.quantity,
        margin = notional / trade.leverage,
        entry = trade.include_entry_fee ? (notional * trade.commission_rate) / 100 : 0,
        funding = trade.include_funding ? ((notional * trade.funding_rate) / 100) * trade.funding_periods : 0;
      const sc = (exit: number, label: string) => {
        const gross =
          (trade.direction === "LONG" ? exit - trade.entry_price : trade.entry_price - exit) * trade.quantity;
        const ef = trade.include_exit_fee ? (exit * trade.quantity * trade.commission_rate) / 100 : 0;
        const net = gross - entry - ef - funding;
        return {
          label,
          exit,
          gross,
          commission: entry + ef,
          funding,
          net,
          pnl_pct_notional: (net / notional) * 100,
          roi_pct_margin: (net / margin) * 100,
          rr: null as number | null,
        };
      };
      const risk = trade.stop_losses.length
        ? Math.max(0, ...trade.stop_losses.map((x, i) => -sc(x, `SL ${i + 1}`).net))
        : null;
      const scenarios = [
        ...trade.stop_losses.map((x, i) => sc(x, `SL ${i + 1}`)),
        ...trade.targets.map((x, i) => {
          const s = sc(x, `Target ${i + 1}`);
          s.rr = risk && risk > 0 ? s.net / risk : null;
          return s;
        }),
      ];
      const entryFeeRate = trade.include_entry_fee ? trade.commission_rate / 100 : 0,
        exitFeeRate = trade.include_exit_fee ? trade.commission_rate / 100 : 0;
      const breakEven =
        trade.direction === "LONG"
          ? exitFeeRate < 1
            ? (trade.entry_price * (1 + entryFeeRate) + funding / trade.quantity) / (1 - exitFeeRate)
            : null
          : (trade.entry_price * (1 - entryFeeRate) - funding / trade.quantity) / (1 + exitFeeRate);
      setAnalysis({
        notional,
        margin,
        entry_fee: entry,
        funding,
        risk,
        risk_pct_margin: risk != null && margin ? (risk / margin) * 100 : null,
        break_even: breakEven,
        liquidation_estimate:
          trade.direction === "LONG"
            ? trade.entry_price * (1 - 1 / trade.leverage)
            : trade.entry_price * (1 + 1 / trade.leverage),
        usdt_inr_rate: fx?.rate ?? null,
        scenarios,
      });
    } finally {
      setBusy(false);
    }
  };
  useEffect(() => {
    calculate();
  }, [trade, fx]);
  const save = async () => {
    if (!trade.title.trim()) {
      setError("Trade title is required.");
      return;
    }
    setBusy(true);
    try {
      const saved = (await api(editing ? `/api/trades/${editing}` : "/api/trades", {
        method: editing ? "PUT" : "POST",
        body: JSON.stringify(trade),
      })) as Trade;
      setEditing(saved.id ?? null);
      await load();
      setTrade(saved);
      setError("");
    } catch (e) {
      setError(messageOf(e, "Could not save trade."));
    } finally {
      setBusy(false);
    }
  };
  const remove = async (id: number) => {
    if (!confirm("Delete this trade?")) return;
    try {
      await api(`/api/trades/${id}`, { method: "DELETE" });
      if (editing === id) {
        setEditing(null);
        setTrade(empty);
      }
      await load();
    } catch (e) {
      setError(messageOf(e, "Could not delete trade."));
    }
  };
  // Amounts in the local currency set on the server (FX_PROVIDER_CURRENCY), e.g. INR or EUR.
  const quote = fx?.quote ?? "";
  const inLocal = (x: number | null | undefined) =>
    x == null || !Number.isFinite(x) || !quote
      ? "—"
      : new Intl.NumberFormat(undefined, { style: "currency", currency: quote }).format(x);
  const local = (x: number | null | undefined) => (x == null || !fx?.rate ? "—" : inLocal(x * fx.rate));
  return (
    <div className="app">
      <header>
        <div className="brand">
          <div className="logo">₿</div>
          <div>
            <h1>CryptoEdge</h1>
            <p>Futures risk, fees, R:R & trade journal</p>
          </div>
        </div>
        <div className="fx">
          <b>{fx ? `USDT/${quote} ${inLocal(fx.rate)}` : "USDT rate"}</b>
          <span>
            {fx ? `${fx.source} • ${new Date(fx.fetched_at).toLocaleString()}` : "Rate unavailable"}
          </span>
          <button
            className="small"
            onClick={async () => {
              try {
                setFx((await api("/api/fx/refresh", { method: "POST" })) as Fx);
                setError("");
              } catch (e) {
                setError(messageOf(e, "Could not refresh FX rate."));
              }
            }}
          >
            Refresh
          </button>
        </div>
      </header>
      <div className="accountbar">
        <span>Private workspace</span>
        <button
          className="small"
          onClick={() => {
            localStorage.removeItem("cryptoedge_token");
            window.location.reload();
          }}
        >
          Sign out
        </button>
      </div>
      <nav>
        <button className={tab === "calculator" ? "active" : ""} onClick={() => setTab("calculator")}>
          Calculator
        </button>
        <button className={tab === "journal" ? "active" : ""} onClick={() => setTab("journal")}>
          Trade Journal ({trades.length})
        </button>
      </nav>
      {error && <div className="error">{error}</div>}
      {tab === "calculator" ? (
        <div className="layout">
          <section className="panel form">
            <div className="panel-head">
              <h2>{editing ? "Edit trade" : "New trade"}</h2>
              {editing && (
                <button
                  className="small"
                  onClick={() => {
                    setEditing(null);
                    setTrade(empty);
                  }}
                >
                  New
                </button>
              )}
            </div>
            <Field label="Trade title">
              <input
                value={trade.title}
                placeholder="e.g. BTC breakout #01"
                onChange={(e) => set("title", e.target.value)}
              />
            </Field>
            <div className="two">
              <Field label="Symbol">
                <input value={trade.symbol} onChange={(e) => set("symbol", e.target.value.toUpperCase())} />
              </Field>
              <Field label="Direction">
                <select
                  value={trade.direction}
                  onChange={(e) => set("direction", e.target.value as Trade["direction"])}
                >
                  <option>LONG</option>
                  <option>SHORT</option>
                </select>
              </Field>
            </div>
            <div className="two">
              <Field label="Leverage">
                <Num value={trade.leverage} onChange={(n) => set("leverage", n)} />
              </Field>
              <Field label="Quantity">
                <Num value={trade.quantity} onChange={(n) => set("quantity", n)} />
              </Field>
            </div>
            <div className="two">
              <Field label="Entry price">
                <Num value={trade.entry_price} onChange={(n) => set("entry_price", n)} />
              </Field>
              <Field label="Commission %">
                <Num value={trade.commission_rate} onChange={(n) => set("commission_rate", n)} />
              </Field>
            </div>
            <div className="two">
              <Field label="Funding rate %">
                <Num value={trade.funding_rate} onChange={(n) => set("funding_rate", n)} />
              </Field>
              <Field label="Funding periods">
                <Num
                  value={trade.funding_periods}
                  onChange={(n) => set("funding_periods", Math.max(0, Math.floor(n)))}
                />
              </Field>
            </div>
            <div className="two">
              <Field label="Exchange">
                <select value={trade.exchange || "manual"} onChange={(e) => set("exchange", e.target.value)}>
                  <option value="manual">Manual</option>
                  <option value="binance">Binance</option>
                </select>
              </Field>
              <Field label="Margin mode">
                <select
                  value={trade.margin_mode || "isolated"}
                  onChange={(e) => set("margin_mode", e.target.value as NonNullable<Trade["margin_mode"]>)}
                >
                  <option value="isolated">Isolated</option>
                  <option value="cross">Cross</option>
                </select>
              </Field>
            </div>
            <div className="toolbox">
              <div className="section-title">Risk-based position sizing</div>
              <div className="two">
                <Field label="Risk amount (USDT)">
                  <Num value={riskInput} onChange={setRiskInput} />
                </Field>
                <div className="field">
                  <span>&nbsp;</span>
                  <button
                    className="small full"
                    onClick={async () => {
                      try {
                        if (!trade.stop_losses[0]) throw new Error("Add an SL first.");
                        const r = (await api("/api/risk/position-size", {
                          method: "POST",
                          body: JSON.stringify({
                            entry: trade.entry_price,
                            stop: trade.stop_losses[0],
                            risk_amount: riskInput,
                            leverage: trade.leverage,
                          }),
                        })) as PositionSize;
                        setSizeResult(r);
                        set("quantity", r.quantity);
                        setError("");
                      } catch (e) {
                        setError(messageOf(e, "Could not calculate position size."));
                      }
                    }}
                  >
                    Size from SL
                  </button>
                </div>
              </div>
              {sizeResult && (
                <div className="muted">
                  Qty {money(sizeResult.quantity)} • Notional {money(sizeResult.notional)} USDT • Margin{" "}
                  {money(sizeResult.margin)} USDT • SL distance {sizeResult.stop_distance_pct.toFixed(2)}%
                </div>
              )}
            </div>
            <div className="marketbar">
              <button
                className="small"
                disabled={trade.exchange !== "binance"}
                title={
                  trade.exchange === "binance"
                    ? undefined
                    : "Choose Binance as the exchange to fetch live prices"
                }
                onClick={async () => {
                  try {
                    setMarket(
                      (await api(
                        `/api/market/${trade.exchange || "manual"}/${encodeURIComponent(trade.symbol)}`,
                      )) as Market,
                    );
                    setError("");
                  } catch (e) {
                    setError(messageOf(e, "Could not fetch market data."));
                  }
                }}
              >
                Fetch market data
              </button>
              {market && (
                <span>
                  Last {money(market.last)} • Mark {money(market.mark)} • Funding{" "}
                  {market.funding_rate == null ? "—" : (market.funding_rate * 100).toFixed(4) + "%"}
                </span>
              )}
            </div>
            <Levels label="Stop losses" values={trade.stop_losses} onChange={(x) => set("stop_losses", x)} />
            <Levels label="Targets" values={trade.targets} onChange={(x) => set("targets", x)} />
            <div className="checks">
              <label>
                <input
                  type="checkbox"
                  checked={trade.include_entry_fee}
                  onChange={(e) => set("include_entry_fee", e.target.checked)}
                />{" "}
                Entry fee
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={trade.include_exit_fee}
                  onChange={(e) => set("include_exit_fee", e.target.checked)}
                />{" "}
                Exit fee
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={trade.include_funding}
                  onChange={(e) => set("include_funding", e.target.checked)}
                />{" "}
                Funding
              </label>
            </div>
            <div className="two">
              <Field label="Journal status">
                <select
                  value={trade.status || "OPEN"}
                  onChange={(e) => set("status", e.target.value as NonNullable<Trade["status"]>)}
                >
                  <option>OPEN</option>
                  <option>CLOSED</option>
                  <option>CANCELLED</option>
                </select>
              </Field>
              <Field label="Actual exit price">
                <Num
                  value={trade.actual_exit_price || 0}
                  onChange={(n) => set("actual_exit_price", n || null)}
                />
              </Field>
            </div>
            <Field label="Realized P&L (optional override)">
              <Num value={trade.realized_pnl || 0} onChange={(n) => set("realized_pnl", n || null)} />
            </Field>
            <Field label="Notes">
              <textarea
                value={trade.notes || ""}
                onChange={(e) => set("notes", e.target.value)}
                placeholder="Setup, thesis, invalidation, execution notes..."
              />
            </Field>
            <button className="primary" onClick={save} disabled={busy}>
              {busy ? "Saving..." : editing ? "Update trade" : "Save trade"}
            </button>
          </section>
          <main className="main">
            <div className="cards">
              {[
                ["Margin", analysis?.margin, local(analysis?.margin), "blue"],
                ["Position notional", analysis?.notional, local(analysis?.notional), ""],
                ["Entry fee", analysis?.entry_fee, local(analysis?.entry_fee), "amber"],
                ["Funding", analysis?.funding, local(analysis?.funding), "amber"],
                ["Risk", analysis?.risk, local(analysis?.risk), "red"],
                [
                  "Risk / margin",
                  analysis?.risk_pct_margin,
                  analysis?.risk_pct_margin == null ? "—" : analysis.risk_pct_margin.toFixed(2) + "%",
                  "red",
                ],
                ["Break-even", analysis?.break_even, local(analysis?.break_even), "blue"],
                [
                  "Estimated Liquidation",
                  analysis?.liquidation_estimate,
                  local(analysis?.liquidation_estimate),
                  "red",
                ],
              ].map(([a, b, c, cl]) => (
                <div className="card" key={a as string}>
                  <span>{a}</span>
                  <b className={cl as string}>
                    {typeof b === "number" && a === "Risk / margin" ? c : money(b as number) + " USDT"}
                  </b>
                  <small>{a === "Risk / margin" ? "" : c}</small>
                </div>
              ))}
            </div>
            <section className="panel">
              <div className="panel-head">
                <h2>Scenario analysis</h2>
                <span className="badge">
                  {trade.direction} • {trade.symbol}
                </span>
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Scenario</th>
                      <th>Exit</th>
                      <th>Gross</th>
                      <th>Fees</th>
                      <th>Funding</th>
                      <th>Net P&L</th>
                      <th>P&L %</th>
                      <th>ROI</th>
                      <th>R:R</th>
                    </tr>
                  </thead>
                  <tbody>
                    {analysis?.scenarios.map((s) => (
                      <tr key={s.label}>
                        <td className={s.label.startsWith("SL") ? "red" : "green"}>{s.label}</td>
                        <td>{money(s.exit)}</td>
                        <td>{money(s.gross)}</td>
                        <td>{money(s.commission)}</td>
                        <td>{money(s.funding)}</td>
                        <td className={s.net >= 0 ? "green" : "red"}>{money(s.net)}</td>
                        <td className={s.net >= 0 ? "green" : "red"}>{s.pnl_pct_notional.toFixed(2)}%</td>
                        <td className={s.net >= 0 ? "green" : "red"}>{s.roi_pct_margin.toFixed(2)}%</td>
                        <td>{s.rr == null ? "—" : s.rr.toFixed(2) + ":1"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
            <section className="panel economics">
              <h2>Calculation notes</h2>
              <div className="notes">
                <span>✓ Saved trades store a snapshot of the USDT rate.</span>
                <span>✓ The USDT rate is cached and refreshed every few hours.</span>
                <span>✓ Liquidation is estimated; maintenance margin and risk tiers vary by exchange.</span>
                <span>✓ Mark price, margin mode, fees and exchange rules affect liquidation.</span>
              </div>
            </section>
          </main>
        </div>
      ) : (
        <section className="panel journal">
          <div className="panel-head">
            <h2>Saved trades</h2>
            <button
              className="primary small"
              onClick={() => {
                setTab("calculator");
                setEditing(null);
                setTrade(empty);
              }}
            >
              + New trade
            </button>
          </div>
          {trades.length === 0 ? (
            <div className="empty">No trades yet.</div>
          ) : (
            <div className="journal-list">
              {trades.map((t) => (
                <div className="trade-row" key={t.id}>
                  <div>
                    <b>{t.title}</b>
                    <div className="muted">
                      {t.symbol} •{" "}
                      <span className={t.direction === "LONG" ? "green" : "red"}>{t.direction}</span> •{" "}
                      {t.leverage}x • Entry {money(t.entry_price)}
                    </div>
                    <small>
                      USDT/{quote} snapshot: {inLocal(t.usdt_inr_rate)} • Status: {t.status || "OPEN"}
                      {t.realized_pnl != null ? ` • Realized P&L ${money(t.realized_pnl)} USDT` : ""}
                    </small>
                  </div>
                  <div className="row-actions">
                    <button
                      className="small"
                      onClick={() => {
                        setTrade(t);
                        setEditing(t.id!);
                        setTab("calculator");
                      }}
                    >
                      Edit
                    </button>
                    <button className="small danger" onClick={() => remove(t.id!)}>
                      Delete
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<Root />);
