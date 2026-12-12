import { useEffect, useState } from "react";
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
} from "recharts";
import { api, postJson, uploadCsv } from "../api";

const CATEGORIES = ["Food", "Groceries", "Travel", "Shopping", "Bills",
  "Entertainment", "Health", "Education", "Fuel"];
const inr = (n) => "Rs " + Math.round(n || 0).toLocaleString("en-IN");

function Card({ title, children }) {
  return (
    <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 shadow-sm p-5">
      <h3 className="font-semibold text-slate-800 dark:text-slate-100 mb-4">{title}</h3>
      {children}
    </div>
  );
}

function Anomalies() {
  const [rows, setRows] = useState(null);
  useEffect(() => {
    api("/ml/anomalies", { limit: 10 }).then(setRows).catch(() => setRows([]));
  }, []);

  return (
    <Card title="Flagged transactions (Isolation Forest)">
      {!rows ? <p className="text-slate-500">Loading...</p>
        : rows.length === 0 ? <p className="text-slate-500">No unusual transactions found.</p>
        : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-slate-700 dark:text-slate-200">
              <thead><tr className="text-left border-b">
                <th className="py-1">When</th><th>Merchant</th><th>City</th>
                <th className="text-right">Amount</th><th className="pl-4">Why flagged</th>
              </tr></thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.txn_id} className="border-b last:border-0">
                    <td className="py-1 whitespace-nowrap">{r.txn_time}</td>
                    <td>{r.merchant}</td><td>{r.city}</td>
                    <td className="text-right">{inr(r.amount)}</td>
                    <td className="pl-4 text-red-600">{r.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
    </Card>
  );
}

function Forecast() {
  const [d, setD] = useState(null);
  useEffect(() => {
    api("/ml/forecast").then(setD).catch(() => setD({ error: true }));
  }, []);

  if (!d) return <Card title="30-day spend forecast"><p className="text-slate-500">Loading...</p></Card>;
  if (d.error) return <Card title="30-day spend forecast"><p className="text-slate-500">Not enough data to forecast.</p></Card>;

  const hist = d.history.map((h) => ({ date: h.date.slice(5), history: h.spend }));
  const last = hist[hist.length - 1];
  const data = [
    ...hist.slice(0, -1),
    { ...last, forecast: last.history },   // joins the two lines
    ...d.forecast.map((f) => ({ date: f.date.slice(5), forecast: f.spend })),
  ];

  return (
    <Card title="30-day spend forecast">
      <p className="text-sm text-slate-500 dark:text-slate-400 mb-2">
        Expected spend over the next 30 days: <b>{inr(d.total_forecast)}</b> (method: {d.method})
      </p>
      <div className="h-64"><ResponsiveContainer>
        <LineChart data={data}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="date" tick={{ fontSize: 10 }} interval={9} />
          <YAxis tick={{ fontSize: 11 }} />
          <Tooltip formatter={(v) => inr(v)} />
          <Legend />
          <Line type="monotone" dataKey="history" stroke="#6366f1" dot={false} name="Actual" />
          <Line type="monotone" dataKey="forecast" stroke="#ef4444" strokeDasharray="5 5" dot={false} name="Forecast" />
        </LineChart>
      </ResponsiveContainer></div>
    </Card>
  );
}

function Budgets() {
  const [b, setB] = useState(null);
  const [cat, setCat] = useState("Food");
  const [amt, setAmt] = useState("");
  const [msg, setMsg] = useState("");

  const load = () => api("/budgets").then(setB).catch(() => setB({ month: "", budgets: [] }));
  useEffect(() => { load(); }, []);

  async function save() {
    try {
      await postJson("/budgets", { category: cat, monthly_limit: Number(amt) });
      setAmt(""); setMsg("Saved"); load();
    } catch (e) { setMsg(e.message); }
  }

  const color = { ok: "bg-emerald-500", warning: "bg-amber-500", over: "bg-red-500" };

  return (
    <Card title={`Budgets${b?.month ? " for " + b.month : ""}`}>
      {!b ? <p className="text-slate-500">Loading...</p> : (
        <div className="space-y-3">
          {b.budgets.map((x) => (
            <div key={x.category}>
              <div className="flex justify-between text-sm text-slate-700 dark:text-slate-200">
                <span>{x.category}</span>
                <span>{inr(x.spent)} / {inr(x.limit)} ({x.used_pct}%)</span>
              </div>
              <div className="h-2 bg-slate-200 dark:bg-slate-700 rounded">
                <div className={`h-2 rounded ${color[x.status]}`}
                  style={{ width: `${Math.min(x.used_pct, 100)}%` }} />
              </div>
            </div>
          ))}
        </div>
      )}
      <div className="flex flex-wrap gap-2 mt-4 items-center">
        <select value={cat} onChange={(e) => setCat(e.target.value)}
          className="border rounded-lg px-2 py-1 dark:bg-slate-700 dark:text-white">
          {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
        </select>
        <input type="number" placeholder="Monthly limit" value={amt} onChange={(e) => setAmt(e.target.value)}
          className="border rounded-lg px-2 py-1 w-36 dark:bg-slate-700 dark:text-white" />
        <button onClick={save} disabled={!amt}
          className="px-3 py-1 rounded-lg bg-indigo-600 text-white text-sm disabled:opacity-50">Set budget</button>
        <span className="text-sm text-slate-500">{msg}</span>
      </div>
    </Card>
  );
}

function UploadBox({ onDone }) {
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);

  async function pick(e) {
    const file = e.target.files[0];
    if (!file) return;
    setBusy(true); setMsg("");
    try {
      const r = await uploadCsv(file);
      setMsg(`Received ${r.rows_received}, loaded ${r.rows_loaded}, rejected ${r.rows_rejected}`);
      onDone();
    } catch (err) { setMsg(err.message); }
    finally { setBusy(false); e.target.value = ""; }
  }

  return (
    <Card title="Upload your transactions (CSV)">
      <p className="text-sm text-slate-500 dark:text-slate-400 mb-2">
        Columns needed: txn_time, amount, category, merchant, payment_mode, status, city
      </p>
      <input type="file" accept=".csv" onChange={pick} disabled={busy}
        className="text-sm text-slate-700 dark:text-slate-200" />
      {msg && <p className="mt-2 text-sm text-indigo-600">{msg}</p>}
    </Card>
  );
}

export default function Extras({ onUploaded }) {
  return (
    <div className="grid lg:grid-cols-2 gap-4 mt-4">
      <div className="lg:col-span-2"><Anomalies /></div>
      <Forecast />
      <Budgets />
      <div className="lg:col-span-2"><UploadBox onDone={onUploaded} /></div>
    </div>
  );
}