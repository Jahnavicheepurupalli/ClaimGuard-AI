import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  FileText,
  IndianRupee,
  CheckCircle2,
  XCircle,
  Clock,
  AlertTriangle,
  Copy,
  TrendingUp,
  Upload,
} from "lucide-react";
import { getDashboard } from "../services/api";
import { formatINR } from "../components/Badge";

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    getDashboard()
      .then(setData)
      .catch(() => setError("Failed to load dashboard data from backend."))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="text-sm text-slate-500 py-12 text-center">Loading dashboard...</div>;
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 text-red-700 rounded-xl p-4 text-sm">
        {error}
      </div>
    );
  }

  const m = data?.metrics || {};
  const cards = [
    { label: "Total Claims", value: m.total_claims || 0, icon: FileText, color: "text-blue-600 bg-blue-50" },
    { label: "Total Claimed", value: formatINR(m.total_claimed), icon: IndianRupee, color: "text-slate-700 bg-slate-100" },
    { label: "Approved Amount", value: formatINR(m.total_approved), icon: CheckCircle2, color: "text-emerald-600 bg-emerald-50" },
    { label: "Rejected Amount", value: formatINR(m.total_rejected), icon: XCircle, color: "text-red-600 bg-red-50" },
    { label: "Pending Review", value: m.pending_review || 0, icon: Clock, color: "text-blue-600 bg-blue-50" },
    { label: "Needs Info", value: m.needs_info || 0, icon: AlertTriangle, color: "text-amber-600 bg-amber-50" },
    { label: "Possible Duplicates", value: m.possible_duplicates || 0, icon: Copy, color: "text-purple-600 bg-purple-50" },
    { label: "Over Policy Limit", value: formatINR(m.total_over_limit), icon: TrendingUp, color: "text-rose-600 bg-rose-50" },
  ];

  const maxCat = Math.max(...(data?.category_breakdown || []).map((c) => c.amount), 1);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Finance Dashboard</h1>
          <p className="text-sm text-slate-500">
            Real-time expense auditing metrics for Meridian Services Pvt Ltd
          </p>
        </div>
        <Link
          to="/upload"
          className="inline-flex items-center gap-2 bg-navy-800 hover:bg-navy-900 text-white px-4 py-2.5 rounded-lg text-sm font-medium transition-colors"
        >
          <Upload className="w-4 h-4" />
          Upload Receipt
        </Link>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {cards.map(({ label, value, icon: Icon, color }) => (
          <div key={label} className="bg-white border border-slate-200 rounded-xl p-5 flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-slate-500 uppercase tracking-wide">{label}</p>
              <p className="text-2xl font-bold text-slate-900 mt-1.5">{value}</p>
            </div>
            <div className={`p-2.5 rounded-lg ${color}`}>
              <Icon className="w-5 h-5" />
            </div>
          </div>
        ))}
      </div>

      {/* Breakdowns */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Category-wise */}
        <div className="bg-white border border-slate-200 rounded-xl p-6">
          <h2 className="text-base font-semibold text-slate-900 mb-4">Category-wise Expenses</h2>
          {data?.category_breakdown?.length ? (
            <div className="space-y-3">
              {data.category_breakdown.map((c) => (
                <div key={c.name}>
                  <div className="flex justify-between text-sm mb-1">
                    <span className="font-medium text-slate-700">{c.name}</span>
                    <span className="text-slate-600">{formatINR(c.amount)}</span>
                  </div>
                  <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-blue-600 rounded-full"
                      style={{ width: `${Math.min(100, (c.amount / maxCat) * 100)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-slate-400 py-8 text-center">
              No expense claims yet. Upload a receipt to see live category analytics.
            </p>
          )}
        </div>

        {/* Audit Outcome Distribution */}
        <div className="bg-white border border-slate-200 rounded-xl p-6">
          <h2 className="text-base font-semibold text-slate-900 mb-4">Audit Outcome Distribution</h2>
          {data?.status_distribution?.length ? (
            <div className="space-y-3">
              {data.status_distribution.map((s) => (
                <div key={s.name} className="flex items-center justify-between py-2 border-b border-slate-100 last:border-0">
                  <span className="text-sm font-medium text-slate-700">{s.name}</span>
                  <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-slate-100 text-slate-800">
                    {s.count} claim{s.count === 1 ? "" : "s"}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-slate-400 py-8 text-center">
              No audit outcomes recorded yet.
            </p>
          )}
        </div>
      </div>

      {/* Top Employees */}
      <div className="bg-white border border-slate-200 rounded-xl p-6">
        <h2 className="text-base font-semibold text-slate-900 mb-4">Top Employees by Claimed Amount</h2>
        {data?.top_employees?.length ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead>
                <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                  <th className="py-2.5 pr-4">Employee ID</th>
                  <th className="py-2.5 pr-4">Name</th>
                  <th className="py-2.5 text-right">Claimed Amount</th>
                </tr>
              </thead>
              <tbody>
                {data.top_employees.map((e) => (
                  <tr key={e.employee_id} className="border-b border-slate-100 last:border-0">
                    <td className="py-2.5 pr-4 font-mono text-xs text-slate-600">{e.employee_id}</td>
                    <td className="py-2.5 pr-4 font-medium text-slate-800">{e.name}</td>
                    <td className="py-2.5 text-right font-semibold text-slate-900">{formatINR(e.amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-sm text-slate-400 py-6 text-center">
            No employee expense data yet.
          </p>
        )}
      </div>
    </div>
  );
}
