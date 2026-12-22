import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getClaims } from "../services/api";
import { AuditBadge, ApprovalBadge, formatINR } from "../components/Badge";

export default function ReviewQueue() {
  const [claims, setClaims] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getClaims()
      .then((all) =>
        setClaims(all.filter((c) => c.approval_status !== "Approved" && c.approval_status !== "Rejected"))
      )
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Finance Review Queue</h1>
        <p className="text-sm text-slate-500">
          Claims awaiting Manager approval, Finance Head sign-off, or additional information.
        </p>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="py-3 px-4">Claim ID</th>
                <th className="py-3 px-4">Employee</th>
                <th className="py-3 px-4">Vendor</th>
                <th className="py-3 px-4">Category</th>
                <th className="py-3 px-4 text-right">Claimed</th>
                <th className="py-3 px-4">Audit Outcome</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={8} className="py-10 text-center text-slate-400">Loading queue...</td></tr>
              ) : claims.length === 0 ? (
                <tr><td colSpan={8} className="py-10 text-center text-slate-400">All caught up! No claims waiting for review.</td></tr>
              ) : (
                claims.map((c) => (
                  <tr key={c.id} className="border-b border-slate-100 hover:bg-slate-50">
                    <td className="py-3 px-4 font-mono text-xs text-slate-600">{c.claim_number}</td>
                    <td className="py-3 px-4 font-medium text-slate-800">{c.employee_name}</td>
                    <td className="py-3 px-4 text-slate-700">{c.vendor_name || "—"}</td>
                    <td className="py-3 px-4 text-slate-600">{c.category || "—"}</td>
                    <td className="py-3 px-4 text-right font-medium text-slate-900">{formatINR(c.total_amount)}</td>
                    <td className="py-3 px-4"><AuditBadge status={c.overall_audit_outcome} /></td>
                    <td className="py-3 px-4"><ApprovalBadge status={c.approval_status} /></td>
                    <td className="py-3 px-4 text-right">
                      <Link
                        to={`/claims/${c.id}`}
                        className="bg-navy-800 hover:bg-navy-900 text-white px-3 py-1.5 rounded-md text-xs font-medium"
                      >
                        Review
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
