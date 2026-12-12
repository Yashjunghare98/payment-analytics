import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { login } from "../api";

const FEATURES = [
  ["📈", "Spending trends, categories and peak hours"],
  ["🛡️", "Machine-learning anomaly detection"],
  ["🔮", "30-day spend forecast and budget tracking"],
];

export default function Login() {
  const [email, setEmail] = useState("user1@demo.com");
  const [password, setPassword] = useState("demo1234");
  const [show, setShow] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();

  async function submit() {
    setBusy(true);
    setError("");
    try {
      await login(email, password);
      navigate("/");
    } catch (e) {
      setError(e.message === "Failed to fetch"
        ? "Cannot reach the server. It may be waking up, please try again in a minute."
        : e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen grid lg:grid-cols-2">
      {/* Brand panel */}
      <div
        className="hidden lg:flex flex-col justify-between text-white p-12 relative overflow-hidden"
        style={{ background: "linear-gradient(135deg,#0f172a 0%,#312e81 55%,#4f46e5 100%)" }}
      >
        <div className="absolute -top-24 -right-24 w-80 h-80 rounded-full bg-white/10 blur-2xl" />
        <div className="absolute -bottom-32 -left-20 w-96 h-96 rounded-full bg-indigo-400/20 blur-3xl" />

        <div className="relative flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-white/15 flex items-center justify-center text-xl font-bold">₹</div>
          <span className="text-lg font-semibold tracking-wide">Payment Analytics</span>
        </div>

        <div className="relative">
          <h2 className="text-4xl font-bold leading-tight">
            Understand every rupee,<br />spot every anomaly.
          </h2>
          <p className="mt-4 text-indigo-100 max-w-md">
            Turn digital payment data into clear insights, fraud-like alerts and forecasts.
          </p>
          <ul className="mt-8 space-y-4">
            {FEATURES.map(([icon, text]) => (
              <li key={text} className="flex items-center gap-3">
                <span className="w-9 h-9 rounded-lg bg-white/10 flex items-center justify-center">{icon}</span>
                <span className="text-indigo-50">{text}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="relative grid grid-cols-3 gap-4 text-center">
          {[["57K+", "Transactions"], ["0.85", "Anomaly F1"], ["13", "Tests passing"]].map(([v, l]) => (
            <div key={l} className="rounded-xl bg-white/10 py-3">
              <p className="text-xl font-bold">{v}</p>
              <p className="text-xs text-indigo-100">{l}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Form panel */}
      <div className="flex items-center justify-center bg-slate-50 p-6">
        <div className="w-full max-w-md">
          <div className="lg:hidden flex items-center gap-3 mb-8 justify-center">
            <div className="w-10 h-10 rounded-xl bg-indigo-600 text-white flex items-center justify-center text-xl font-bold">₹</div>
            <span className="text-lg font-semibold text-slate-800">Payment Analytics</span>
          </div>

          <div className="bg-white rounded-2xl shadow-lg border border-slate-200 p-8">
            <h1 className="text-2xl font-bold text-slate-900">Welcome back</h1>
            <p className="text-sm text-slate-500 mt-1 mb-6">Sign in to view your spending insights</p>

            <label className="block text-sm font-medium text-slate-700 mb-1">Email</label>
            <input
              className="w-full border border-slate-300 rounded-lg px-3 py-2.5 mb-4 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />

            <label className="block text-sm font-medium text-slate-700 mb-1">Password</label>
            <div className="relative mb-4">
              <input
                className="w-full border border-slate-300 rounded-lg px-3 py-2.5 pr-16 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
                type={show ? "text" : "password"}
                placeholder="Your password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && submit()}
              />
              <button
                type="button"
                onClick={() => setShow(!show)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-xs font-medium text-indigo-600"
              >
                {show ? "Hide" : "Show"}
              </button>
            </div>

            {error && (
              <div className="mb-4 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm px-3 py-2">
                {error}
              </div>
            )}

            <button
              onClick={submit}
              disabled={busy}
              className="w-full bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg py-2.5 font-semibold shadow-sm transition disabled:opacity-60"
            >
              {busy ? "Signing in..." : "Sign in"}
            </button>

            <div className="relative my-6">
              <div className="border-t border-slate-200" />
              <span className="absolute left-1/2 -translate-x-1/2 -top-2.5 bg-white px-2 text-xs text-slate-400">or</span>
            </div>

            <button
              type="button"
              onClick={() => { setEmail("user1@demo.com"); setPassword("demo1234"); }}
              className="w-full border border-slate-300 hover:bg-slate-50 text-slate-700 rounded-lg py-2.5 text-sm font-medium transition"
            >
              Use demo account
            </button>
            <p className="text-xs text-slate-400 mt-4 text-center">
              Demo: user1@demo.com / demo1234. The server may take up to a minute to wake up.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}