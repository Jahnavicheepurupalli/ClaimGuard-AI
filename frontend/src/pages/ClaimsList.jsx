import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Search, Eye } from "lucide-react";
import { getClaims } from "../services/api";
import { AuditBadge, ApprovalBadge, formatINR, formatINRNullable } from "../components/Badge";

export default function ClaimsList() {
  const [claims, setClaims] = useState([]);
  const [search, setSearch] = useState("");
  const [outcome, setOutcome] = useState("");
  const [status, setStatus] = useState("");
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    const params = {};
    if (search) params.search = search;
    if (outcome) params.audit_outcome = outcome;
    if (status) params.approval_status = status;
    getClaims(params)
      .then(setClaims)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, [outcome, status]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">All Claims</h1>
          <p className="text-sm text-slate-500">Search, filter, and inspect every submitted expense claim.</p>
        </div>
        <Link
          to="/upload"
          className="bg-navy-800 hover:bg-navy-900 text-white px-4 py-2 rounded-lg text-sm font-medium text-center"
        >
          + New Claim
        </Link>
      </div>

      {/* Filters */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 flex flex-wrap gap-3 items-center">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            placeholder="Search claim #, vendor, bill #, employee..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && load()}
            className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-lg text-sm"
          />
        </div>
        <select value={outcome} onChange={(e) => setOutcome(e.target.value)} className="border border-slate-300 rounded-lg px-3 py-2 text-sm">
          <option value="">All Audit Outcomes</option>
          <option value="Within policy">Within policy</option>
          <option value="Over limit">Over limit</option>
          <option value="Needs info">Needs info</option>
          <option value="Possible duplicate">Possible duplicate</option>
          <option value="Not reimbursable">Not reimbursable</option>
        </select>
        <select value={status} onChange={(e) => setStatus(e.target.value)} className="border border-slate-300 rounded-lg px-3 py-2 text-sm">
          <option value="">All Approval Statuses</option>
          <option value="Pending Review">Pending Review</option>
          <option value="Pending Finance Head">Pending Finance Head</option>
          <option value="Approved">Approved</option>
          <option value="Rejected">Rejected</option>
          <option value="Needs Info">Needs Info</option>
        </select>
        <button onClick={load} className="px-4 py-2 bg-slate-100 hover:bg-slate-200 rounded-lg text-sm font-medium text-slate-700">
          Apply
        </button>
      </div>

      {/* Table */}
      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="py-3 px-4">Claim ID</th>
                <th className="py-3 px-4">Employee</th>
                <th className="py-3 px-4">Date</th>
                <th className="py-3 px-4">Vendor</th>
                <th className="py-3 px-4">Category</th>
                <th className="py-3 px-4 text-right">Claimed</th>
                <th className="py-3 px-4 text-right">Eligible</th>
                <th className="py-3 px-4">Audit Outcome</th>
                <th className="py-3 px-4">Approval</th>
                <th className="py-3 px-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={10} className="py-10 text-center text-slate-400">Loading claims...</td></tr>
              ) : claims.length === 0 ? (
                <tr><td colSpan={10} className="py-10 text-center text-slate-400">No claims found. Upload a receipt to get started.</td></tr>
              ) : (
                claims.map((c) => (
                  <tr key={c.id} className="border-b border-slate-100 hover:bg-slate-50">
                    <td className="py-3 px-4 font-mono text-xs text-slate-600">{c.claim_number}</td>
                    <td className="py-3 px-4">
                      <div className="font-medium text-slate-800">{c.employee_name}</div>
                      <div className="text-xs text-slate-400">{c.department}</div>
                    </td>
                    <td className="py-3 px-4 text-slate-600">{c.expense_date || "—"}</td>
                    <td className="py-3 px-4 text-slate-800">{c.vendor_name || "—"}</td>
                    <td className="py-3 px-4 text-slate-600">{c.category || "—"}</td>
                    <td className="py-3 px-4 text-right font-medium text-slate-900">{formatINRNullable(c.total_amount)}</td>
                    <td className="py-3 px-4 text-right text-emerald-700 font-medium">{c.total_amount == null ? "Pending" : formatINR(c.eligible_amount)}</td>
                    <td className="py-3 px-4"><AuditBadge status={c.overall_audit_outcome} /></td>
                    <td className="py-3 px-4"><ApprovalBadge status={c.approval_status} /></td>
                    <td className="py-3 px-4 text-right">
                      <Link to={`/claims/${c.id}`} className="inline-flex items-center gap-1 text-blue-600 hover:underline text-xs font-medium">
                        <Eye className="w-3.5 h-3.5" /> View
                      </Link>
                    </td>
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
