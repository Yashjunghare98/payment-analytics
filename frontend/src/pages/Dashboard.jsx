import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ResponsiveContainer, LineChart, Line, BarChart, Bar, PieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip,
} from "recharts";
import { api, logout, downloadCsv } from "../api";
import Extras from "../components/Extras";

const COLORS = ["#6366f1", "#10b981", "#f59e0b", "#ef4444", "#06b6d4", "#8b5cf6"];
const CATEGORIES = ["Food", "Groceries", "Travel", "Shopping", "Bills",
  "Entertainment", "Health", "Education", "Fuel"];
const MODES = ["UPI", "Card", "Wallet", "NetBanking"];
const inr = (n) => "Rs " + Math.round(n || 0).toLocaleString("en-IN");
const TYPE_STYLE = {
  alert: "bg-red-50 border-red-300 text-red-800",
  warning: "bg-amber-50 border-amber-300 text-amber-800",
  trend: "bg-indigo-50 border-indigo-300 text-indigo-800",
  tip: "bg-emerald-50 border-emerald-300 text-emerald-800",
};

function Card({ title, children }) {
  return (
    <div className="bg-white dark:bg-slate-800 rounded-2xl shadow p-4">
      <h3 className="font-semibold text-slate-700 dark:text-slate-200 mb-3">{title}</h3>
      {children}
    </div>
  );
}

function Kpi({ label, value }) {
  return (
    <div className="bg-white dark:bg-slate-800 rounded-2xl shadow p-4">
      <p className="text-sm text-slate-500 dark:text-slate-400">{label}</p>
      <p className="text-2xl font-bold text-slate-800 dark:text-white mt-1">{value}</p>
    </div>
  );
}

export default function Dashboard() {
  const navigate = useNavigate();
  const [filters, setFilters] = useState({ start: "", end: "", category: "", mode: "" });
  const [data, setData] = useState(null);
  const [insights, setInsights] = useState([]);
  const [error, setError] = useState("");
  const [dark, setDark] = useState(false);
  const [tick, setTick] = useState(0); // bumps after an upload to reload everything

  useEffect(() => {
    api("/insights").then(setInsights).catch(() => {});
  }, [tick]);

  useEffect(() => {
    setError("");
    Promise.all([
      api("/analytics/summary", filters),
      api("/analytics/monthly", filters),
      api("/analytics/categories", filters),
      api("/analytics/hourly", filters),
      api("/analytics/payment-modes", filters),
      api("/analytics/top-merchants", { ...filters, limit: 8 }),
    ])
      .then(([summary, monthly, categories, hourly, modes, merchants]) =>
        setData({ summary, monthly, categories, hourly, modes, merchants }))
      .catch((e) => setError(e.message));
  }, [filters, tick]);

  const set = (k) => (e) => setFilters({ ...filters, [k]: e.target.value });
  const s = data?.summary;

  return (
    <div className={dark ? "dark" : ""}>
      <div className="min-h-screen bg-slate-100 dark:bg-slate-900 p-4 md:p-6">
        <div className="max-w-7xl mx-auto">
          <div className="flex items-center justify-between mb-4">
            <h1 className="text-2xl font-bold text-slate-800 dark:text-white">Spending Dashboard</h1>
            <div className="flex gap-2">
              <button onClick={() => downloadCsv(filters).catch((e) => setError(e.message))}
                className="px-3 py-1.5 rounded-lg bg-white dark:bg-slate-800 dark:text-white shadow text-sm">
                Export CSV
              </button>
              <button onClick={() => setDark(!dark)}
                className="px-3 py-1.5 rounded-lg bg-white dark:bg-slate-800 dark:text-white shadow text-sm">
                {dark ? "Light" : "Dark"}
              </button>
              <button onClick={() => { logout(); navigate("/login"); }}
                className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-sm">Logout</button>
            </div>
          </div>

          <div className="bg-white dark:bg-slate-800 rounded-2xl shadow p-4 mb-4 flex flex-wrap gap-3 items-end">
            <label className="text-sm text-slate-600 dark:text-slate-300">From
              <input type="date" value={filters.start} onChange={set("start")}
                className="block border rounded-lg px-2 py-1 mt-1 dark:bg-slate-700 dark:text-white" /></label>
            <label className="text-sm text-slate-600 dark:text-slate-300">To
              <input type="date" value={filters.end} onChange={set("end")}
                className="block border rounded-lg px-2 py-1 mt-1 dark:bg-slate-700 dark:text-white" /></label>
            <label className="text-sm text-slate-600 dark:text-slate-300">Category
              <select value={filters.category} onChange={set("category")}
                className="block border rounded-lg px-2 py-1 mt-1 dark:bg-slate-700 dark:text-white">
                <option value="">All</option>
                {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
              </select></label>
            <label className="text-sm text-slate-600 dark:text-slate-300">Payment mode
              <select value={filters.mode} onChange={set("mode")}
                className="block border rounded-lg px-2 py-1 mt-1 dark:bg-slate-700 dark:text-white">
                <option value="">All</option>
                {MODES.map((m) => <option key={m}>{m}</option>)}
              </select></label>
            <button onClick={() => setFilters({ start: "", end: "", category: "", mode: "" })}
              className="text-sm text-indigo-600 underline pb-1">Reset</button>
          </div>

          {error && <p className="text-red-600 mb-3">{error}</p>}
          {!data && !error && <p className="text-slate-500">Loading...</p>}

          {data && (
            <>
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-4">
                <Kpi label="Total spend" value={inr(s.total_spend)} />
                <Kpi label="Transactions" value={s.transactions.toLocaleString("en-IN")} />
                <Kpi label="Average ticket" value={inr(s.avg_ticket)} />
                <Kpi label="Failure rate" value={`${s.failure_rate_pct}%`} />
              </div>

              {insights.length > 0 && (
                <Card title="Insights">
                  <div className="grid md:grid-cols-2 gap-2">
                    {insights.slice(0, 6).map((i, idx) => (
                      <div key={idx} className={`border-l-4 rounded px-3 py-2 text-sm ${TYPE_STYLE[i.type]}`}>
                        {i.message}
                      </div>
                    ))}
                  </div>
                </Card>
              )}

              <div className="grid lg:grid-cols-2 gap-4 mt-4">
                <Card title="Monthly spend">
                  <div className="h-64"><ResponsiveContainer>
                    <LineChart data={data.monthly}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => (v / 1000) + "k"} />
                      <Tooltip formatter={(v) => inr(v)} />
                      <Line type="monotone" dataKey="spend" stroke="#6366f1" strokeWidth={2} />
                    </LineChart>
                  </ResponsiveContainer></div>
                </Card>

                <Card title="Spend by category">
                  <div className="h-64"><ResponsiveContainer>
                    <BarChart data={data.categories} layout="vertical" margin={{ left: 30 }}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis type="number" tick={{ fontSize: 11 }} tickFormatter={(v) => (v / 1000) + "k"} />
                      <YAxis type="category" dataKey="category" tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(v) => inr(v)} />
                      <Bar dataKey="spend" fill="#10b981" />
                    </BarChart>
                  </ResponsiveContainer></div>
                </Card>

                <Card title="Transactions by hour">
                  <div className="h-64"><ResponsiveContainer>
                    <BarChart data={data.hourly}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="hour" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="txns" fill="#f59e0b" />
                    </BarChart>
                  </ResponsiveContainer></div>
                </Card>

                <Card title="Payment mode share">
                  <div className="h-64"><ResponsiveContainer>
                    <PieChart>
                      <Pie data={data.modes} dataKey="txns" nameKey="payment_mode" outerRadius={90}
                        label={(d) => `${d.payment_mode} ${d.share_pct}%`}>
                        {data.modes.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                      </Pie>
                      <Tooltip />
                    </PieChart>
                  </ResponsiveContainer></div>
                </Card>
              </div>

              <div className="mt-4">
                <Card title="Top merchants">
                  <table className="w-full text-sm text-slate-700 dark:text-slate-200">
                    <thead><tr className="text-left border-b">
                      <th className="py-1">Merchant</th><th>Transactions</th><th className="text-right">Spend</th>
                    </tr></thead>
                    <tbody>
                      {data.merchants.map((m) => (
                        <tr key={m.merchant} className="border-b last:border-0">
                          <td className="py-1">{m.merchant}</td><td>{m.txns}</td>
                          <td className="text-right">{inr(m.spend)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </Card>
              </div>

              <Extras onUploaded={() => setTick((t) => t + 1)} />
            </>
          )}
        </div>
      </div>
    </div>
  );
}