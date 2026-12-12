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
  alert: "bg-red-50 border-red-400 text-red-800 dark:bg-red-950/40 dark:text-red-200",
  warning: "bg-amber-50 border-amber-400 text-amber-800 dark:bg-amber-950/40 dark:text-amber-200",
  trend: "bg-indigo-50 border-indigo-400 text-indigo-800 dark:bg-indigo-950/40 dark:text-indigo-200",
  tip: "bg-emerald-50 border-emerald-400 text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200",
};

const TONES = {
  indigo: "bg-indigo-100 text-indigo-600 dark:bg-indigo-500/20 dark:text-indigo-300",
  emerald: "bg-emerald-100 text-emerald-600 dark:bg-emerald-500/20 dark:text-emerald-300",
  amber: "bg-amber-100 text-amber-600 dark:bg-amber-500/20 dark:text-amber-300",
  rose: "bg-rose-100 text-rose-600 dark:bg-rose-500/20 dark:text-rose-300",
};

const field =
  "block border border-slate-300 dark:border-slate-600 rounded-lg px-2.5 py-1.5 mt-1 text-sm bg-white dark:bg-slate-700 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500";

function Card({ title, children }) {
  return (
    <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 shadow-sm p-5">
      <h3 className="font-semibold text-slate-800 dark:text-slate-100 mb-4">{title}</h3>
      {children}
    </div>
  );
}

function Kpi({ label, value, icon, tone }) {
  return (
    <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 shadow-sm p-5 flex items-center gap-4">
      <div className={`w-12 h-12 rounded-xl flex items-center justify-center text-xl ${TONES[tone]}`}>{icon}</div>
      <div>
        <p className="text-sm text-slate-500 dark:text-slate-400">{label}</p>
        <p className="text-2xl font-bold text-slate-900 dark:text-white mt-0.5">{value}</p>
      </div>
    </div>
  );
}

function Skeleton() {
  return (
    <div className="animate-pulse space-y-4">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[0, 1, 2, 3].map((i) => <div key={i} className="h-24 rounded-2xl bg-slate-200 dark:bg-slate-800" />)}
      </div>
      <div className="h-40 rounded-2xl bg-slate-200 dark:bg-slate-800" />
      <div className="grid lg:grid-cols-2 gap-4">
        {[0, 1].map((i) => <div key={i} className="h-72 rounded-2xl bg-slate-200 dark:bg-slate-800" />)}
      </div>
    </div>
  );
}

export default function Dashboard() {
  const navigate = useNavigate();
  const [filters, setFilters] = useState({ start: "", end: "", category: "", mode: "" });
  const [data, setData] = useState(null);
  const [insights, setInsights] = useState([]);
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [dark, setDark] = useState(false);
  const [tick, setTick] = useState(0); // bumps after an upload to reload everything

  useEffect(() => {
    api("/auth/me").then((u) => setName(u.name)).catch(() => {});
  }, []);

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

  // chart colours that stay readable in both themes
  const grid = dark ? "#334155" : "#e2e8f0";
  const tick_ = { fontSize: 11, fill: dark ? "#cbd5e1" : "#64748b" };
  const tip = {
    contentStyle: {
      background: dark ? "#1e293b" : "#ffffff",
      border: `1px solid ${dark ? "#334155" : "#e2e8f0"}`,
      borderRadius: 8,
      color: dark ? "#f1f5f9" : "#0f172a",
    },
  };

  return (
    <div className={dark ? "dark" : ""}>
      <div className="min-h-screen bg-slate-100 dark:bg-slate-900">
        {/* Sticky header */}
        <header className="sticky top-0 z-10 bg-white/80 dark:bg-slate-900/80 backdrop-blur border-b border-slate-200 dark:border-slate-700">
          <div className="max-w-7xl mx-auto px-4 md:px-6 py-3 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-xl bg-indigo-600 text-white flex items-center justify-center font-bold">₹</div>
              <div>
                <h1 className="text-lg font-bold text-slate-900 dark:text-white leading-tight">Spending Dashboard</h1>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  {name ? `Welcome, ${name}` : "Payment Analytics"}
                </p>
              </div>
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => downloadCsv(filters).catch((e) => setError(e.message))}
                className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-800 dark:text-white text-sm hover:bg-slate-50 dark:hover:bg-slate-700"
              >
                Export CSV
              </button>
              <button
                onClick={() => setDark(!dark)}
                className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-800 dark:text-white text-sm hover:bg-slate-50 dark:hover:bg-slate-700"
              >
                {dark ? "☀️ Light" : "🌙 Dark"}
              </button>
              <button
                onClick={() => { logout(); navigate("/login"); }}
                className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium"
              >
                Logout
              </button>
            </div>
          </div>
        </header>

        <main className="max-w-7xl mx-auto p-4 md:p-6">
          {/* Filters */}
          <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 shadow-sm p-4 mb-4 flex flex-wrap gap-4 items-end">
            <label className="text-sm text-slate-600 dark:text-slate-300">From
              <input type="date" value={filters.start} onChange={set("start")} className={field} /></label>
            <label className="text-sm text-slate-600 dark:text-slate-300">To
              <input type="date" value={filters.end} onChange={set("end")} className={field} /></label>
            <label className="text-sm text-slate-600 dark:text-slate-300">Category
              <select value={filters.category} onChange={set("category")} className={field}>
                <option value="">All</option>
                {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
              </select></label>
            <label className="text-sm text-slate-600 dark:text-slate-300">Payment mode
              <select value={filters.mode} onChange={set("mode")} className={field}>
                <option value="">All</option>
                {MODES.map((m) => <option key={m}>{m}</option>)}
              </select></label>
            <button
              onClick={() => setFilters({ start: "", end: "", category: "", mode: "" })}
              className="text-sm text-indigo-600 dark:text-indigo-300 font-medium pb-2 hover:underline"
            >
              Reset filters
            </button>
          </div>

          {error && (
            <div className="mb-4 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm px-4 py-2">{error}</div>
          )}
          {!data && !error && <Skeleton />}

          {data && (
            <>
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-4">
                <Kpi label="Total spend" value={inr(s.total_spend)} icon="💰" tone="indigo" />
                <Kpi label="Transactions" value={s.transactions.toLocaleString("en-IN")} icon="🧾" tone="emerald" />
                <Kpi label="Average ticket" value={inr(s.avg_ticket)} icon="🎯" tone="amber" />
                <Kpi label="Failure rate" value={`${s.failure_rate_pct}%`} icon="⚠️" tone="rose" />
              </div>

              {insights.length > 0 && (
                <Card title="Insights">
                  <div className="grid md:grid-cols-2 gap-2">
                    {insights.slice(0, 6).map((i, idx) => (
                      <div key={idx} className={`border-l-4 rounded-lg px-3 py-2 text-sm ${TYPE_STYLE[i.type]}`}>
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
                      <CartesianGrid strokeDasharray="3 3" stroke={grid} />
                      <XAxis dataKey="month" tick={tick_} />
                      <YAxis tick={tick_} tickFormatter={(v) => (v / 1000) + "k"} />
                      <Tooltip formatter={(v) => inr(v)} {...tip} />
                      <Line type="monotone" dataKey="spend" stroke="#6366f1" strokeWidth={2.5} dot={false} />
                    </LineChart>
                  </ResponsiveContainer></div>
                </Card>

                <Card title="Spend by category">
                  <div className="h-64"><ResponsiveContainer>
                    <BarChart data={data.categories} layout="vertical" margin={{ left: 30 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke={grid} />
                      <XAxis type="number" tick={tick_} tickFormatter={(v) => (v / 1000) + "k"} />
                      <YAxis type="category" dataKey="category" tick={tick_} />
                      <Tooltip formatter={(v) => inr(v)} {...tip} />
                      <Bar dataKey="spend" fill="#10b981" radius={[0, 4, 4, 0]} />
                    </BarChart>
                  </ResponsiveContainer></div>
                </Card>

                <Card title="Transactions by hour">
                  <div className="h-64"><ResponsiveContainer>
                    <BarChart data={data.hourly}>
                      <CartesianGrid strokeDasharray="3 3" stroke={grid} />
                      <XAxis dataKey="hour" tick={tick_} />
                      <YAxis tick={tick_} />
                      <Tooltip {...tip} />
                      <Bar dataKey="txns" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer></div>
                </Card>

                <Card title="Payment mode share">
                  <div className="h-64"><ResponsiveContainer>
                    <PieChart>
                      <Pie data={data.modes} dataKey="txns" nameKey="payment_mode" innerRadius={50} outerRadius={90}
                        paddingAngle={2}
                        label={(d) => `${d.payment_mode} ${d.share_pct}%`}>
                        {data.modes.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                      </Pie>
                      <Tooltip {...tip} />
                    </PieChart>
                  </ResponsiveContainer></div>
                </Card>
              </div>

              <div className="mt-4">
                <Card title="Top merchants">
                  <table className="w-full text-sm text-slate-700 dark:text-slate-200">
                    <thead>
                      <tr className="text-left text-slate-500 dark:text-slate-400 border-b border-slate-200 dark:border-slate-700">
                        <th className="py-2 font-medium">Merchant</th>
                        <th className="font-medium">Transactions</th>
                        <th className="text-right font-medium">Spend</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.merchants.map((m) => (
                        <tr key={m.merchant} className="border-b border-slate-100 dark:border-slate-700/60 last:border-0">
                          <td className="py-2 font-medium">{m.merchant}</td>
                          <td>{m.txns}</td>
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

          <footer className="text-center text-xs text-slate-400 dark:text-slate-500 mt-8 pb-4">
            Digital Payment Transaction Analytics · Synthetic data for demonstration
          </footer>
        </main>
      </div>
    </div>
  );
}