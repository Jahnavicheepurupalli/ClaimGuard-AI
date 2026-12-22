import React, { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { getReportSummary, getCsvExportUrl, getPdfExportUrl } from "../services/api";
import { formatINR } from "../components/Badge";

export default function Reports() {
  const [rows, setRows] = useState([]);
  const [month, setMonth] = useState("12");
  const [year, setYear] = useState("2026");
  const [department, setDepartment] = useState("");
  const [loading, setLoading] = useState(true);

  const params = {
    month: month || undefined,
    year: year || undefined,
    department: department || undefined,
  };

  useEffect(() => {
    setLoading(true);
    getReportSummary(params)
      .then(setRows)
      .finally(() => setLoading(false));
  }, [month, year, department]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Month-End Reports</h1>
          <p className="text-sm text-slate-500">Export live employee expense summaries in CSV or PDF format.</p>
        </div>
        <div className="flex gap-2">
          <a
            href={getCsvExportUrl(params)}
            className="inline-flex items-center gap-1.5 bg-white border border-slate-300 hover:bg-slate-50 text-slate-800 px-4 py-2 rounded-lg text-sm font-medium"
          >
            <Download className="w-4 h-4" /> Export CSV
          </a>
          <a
            href={getPdfExportUrl(params)}
            className="inline-flex items-center gap-1.5 bg-navy-800 hover:bg-navy-900 text-white px-4 py-2 rounded-lg text-sm font-medium"
          >
            <Download className="w-4 h-4" /> Export PDF
          </a>
        </div>
      </div>

      {/* Filters */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 flex flex-wrap gap-3">
        <select value={month} onChange={(e) => setMonth(e.target.value)} className="border border-slate-300 rounded-lg px-3 py-2 text-sm">
          <option value="">All Months</option>
          {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
            <option key={m} value={m}>Month {m}</option>
          ))}
        </select>
        <select value={year} onChange={(e) => setYear(e.target.value)} className="border border-slate-300 rounded-lg px-3 py-2 text-sm">
          <option value="">All Years</option>
          <option value="2026">2026</option>
          <option value="2027">2027</option>
        </select>
        <select value={department} onChange={(e) => setDepartment(e.target.value)} className="border border-slate-300 rounded-lg px-3 py-2 text-sm">
          <option value="">All Departments</option>
          <option>Sales</option>
          <option>Delivery</option>
          <option>Support</option>
          <option>Consulting</option>
          <option>Finance</option>
        </select>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="py-3 px-4">Emp ID</th>
                <th className="py-3 px-4">Name</th>
                <th className="py-3 px-4">Dept</th>
                <th className="py-3 px-4 text-right">Claimed</th>
                <th className="py-3 px-4 text-right">Eligible</th>
                <th className="py-3 px-4 text-right">Approved</th>
                <th className="py-3 px-4 text-right">Rejected</th>
                <th className="py-3 px-4 text-right">Pending</th>
                <th className="py-3 px-4 text-center">Violations</th>
                <th className="py-3 px-4 text-center">Duplicates</th>
                <th className="py-3 px-4">Status</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={11} className="py-10 text-center text-slate-400">Generating report...</td></tr>
              ) : rows.length === 0 ? (
                <tr><td colSpan={11} className="py-10 text-center text-slate-400">No records match the selected filters.</td></tr>
              ) : (
                rows.map((r) => (
                  <tr key={r["Employee ID"]} className="border-b border-slate-100 hover:bg-slate-50">
                    <td className="py-3 px-4 font-mono text-xs text-slate-600">{r["Employee ID"]}</td>
                    <td className="py-3 px-4 font-medium text-slate-800">{r["Employee Name"]}</td>
                    <td className="py-3 px-4 text-slate-600">{r["Department"]}</td>
                    <td className="py-3 px-4 text-right font-medium">{formatINR(r["Total Claimed (INR)"])}</td>
                    <td className="py-3 px-4 text-right text-emerald-700">{formatINR(r["Eligible Amount (INR)"])}</td>
                    <td className="py-3 px-4 text-right text-emerald-700">{formatINR(r["Approved Amount (INR)"])}</td>
                    <td className="py-3 px-4 text-right text-red-600">{formatINR(r["Rejected Amount (INR)"])}</td>
                    <td className="py-3 px-4 text-right text-slate-600">{formatINR(r["Pending Amount (INR)"])}</td>
                    <td className="py-3 px-4 text-center font-semibold text-amber-700">{r["Policy Violations"]}</td>
                    <td className="py-3 px-4 text-center font-semibold text-purple-700">{r["Duplicate Claims"]}</td>
                    <td className="py-3 px-4 text-xs text-slate-700">{r["Approval Status"]}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
