import { useState } from "react";
import MapView, { COLORS, LEVELS, fmtT } from "./MapView.jsx";
import "./styles.css";

const dur = (s) => `${Math.floor(s / 3600)}h ${Math.round((s % 3600) / 60)}m`;
const toInput = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 16);

export default function App() {
  const [f, setF] = useState({ origin: "Chicago, IL", destination: "Denver, CO", departure: toInput(new Date(Date.now() + 36e5)), load: 42000, interval: 25 });
  const [data, setData] = useState(null), [sel, setSel] = useState(0), [busy, setBusy] = useState(false), [err, setErr] = useState("");
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function go(departure = f.departure) {
    setBusy(true); setErr("");
    try {
      const res = await fetch("/api/plan", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ origin: f.origin, destination: f.destination, departure: new Date(departure).toISOString(), load_lbs: +f.load, interval: +f.interval }) });
      const j = await res.json();
      if (!res.ok) throw new Error(j.error);
      setData(j); setSel(j.recommended);
    } catch (e) { setErr(e.message || "Request failed"); }
    setBusy(false);
  }
  const leave = (ts) => { const d = toInput(new Date(ts * 1000)); setF({ ...f, departure: d }); go(d); };
  const route = data?.routes[sel];

  return (
    <div className="app">
      <aside>
        <h1>🚚 Weather-aware routing</h1>
        <form onSubmit={(e) => { e.preventDefault(); go(); }}>
          <input value={f.origin} onChange={set("origin")} placeholder="Origin" />
          <input value={f.destination} onChange={set("destination")} placeholder="Destination" />
          <input type="datetime-local" value={f.departure} onChange={set("departure")} />
          <div className="row">
            <input type="number" min="0" max="100000" step="500" value={f.load} onChange={set("load")} title="Load weight (lb)" />
            <select value={f.interval} onChange={set("interval")}>{[10, 25, 50].map((m) => <option key={m} value={m}>every {m} mi</option>)}</select>
          </div>
          <button disabled={busy}>{busy ? "Analysing weather…" : "Find safest route"}</button>
        </form>
        {err && <p className="err">{err}</p>}
        {data && <>
          <p className="reason">✅ Route {data.routes[data.recommended].label} recommended. {data.reason}.</p>
          {data.routes.map((r) => {
            const s = r.summary;
            return (
              <div key={r.index} className={"card" + (r.index === sel ? " on" : "")} onClick={() => setSel(r.index)}>
                <b>Route {r.label}</b> {r.tags.map((t) => <span key={t} className="tag">{t}</span>)}
                <div>{s.miles} mi · {dur(s.secs)} · arrive {fmtT(s.eta)}</div>
                <div className="bar">{s.by_level.map((m, i) => <i key={i} style={{ width: (m / s.miles) * 100 + "%", background: COLORS[i] }} title={`${LEVELS[i]}: ${m} mi`} />)}</div>
                <small>Severe {s.by_level[3]} · High {s.by_level[2]} · No-travel {s.by_level[4]} mi · avg risk {s.avg}</small>
              </div>);
          })}
          <h3>Best departure in the next 24h</h3>
          <div className="strip">{data.windows.map((w) => (
            <i key={w.ts} style={{ background: COLORS[w.grade] }} onClick={() => leave(w.ts)}
              title={`${fmtT(w.ts)} → Route ${data.routes[w.best].label}: ${w.severe} mi severe+, ${w.high} mi high, ${dur(w.secs)}`} />))}</div>
          <small>Click a block to re-plan from that departure; colour = worst risk on the best route that hour.</small>
          <h3>Route {route.label} checkpoints</h3>
          <table><tbody>{route.checkpoints.map((c) => (
            <tr key={c.mile}><td>{c.mile}</td><td>{fmtT(c.eta)}</td><td style={{ color: COLORS[c.level] }}>●</td>
              <td>{LEVELS[c.level]}{c.drivers.load_rule ? " ⚖" : ""}</td><td>{c.wind.toFixed(0)}mph</td></tr>))}</tbody></table>
        </>}
      </aside>
      <MapView data={data} sel={sel} onSelect={setSel} />
    </div>);
}
