import React from "react";

const AUDIT_STYLES = {
  "Within policy": "bg-emerald-50 text-emerald-700 border-emerald-200",
  "Over limit": "bg-red-50 text-red-700 border-red-200",
  "Needs info": "bg-amber-50 text-amber-700 border-amber-200",
  "Possible duplicate": "bg-purple-50 text-purple-700 border-purple-200",
  "Not reimbursable": "bg-rose-50 text-rose-700 border-rose-200",
};

const APPROVAL_STYLES = {
  Approved: "bg-emerald-50 text-emerald-700 border-emerald-200",
  Rejected: "bg-red-50 text-red-700 border-red-200",
  "Pending Review": "bg-blue-50 text-blue-700 border-blue-200",
  "Manager Approved": "bg-indigo-50 text-indigo-700 border-indigo-200",
  "Pending Finance Head": "bg-orange-50 text-orange-700 border-orange-200",
  "Needs Info": "bg-amber-50 text-amber-700 border-amber-200",
};

export function AuditBadge({ status }) {
  const cls = AUDIT_STYLES[status] || "bg-slate-100 text-slate-700 border-slate-200";
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${cls}`}>
      {status || "Unknown"}
    </span>
  );
}

export function ApprovalBadge({ status }) {
  const cls = APPROVAL_STYLES[status] || "bg-slate-100 text-slate-700 border-slate-200";
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${cls}`}>
      {status || "Pending Review"}
    </span>
  );
}

export function formatINR(val) {
  const num = Number(val || 0);
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(num);
}

export function formatINRNullable(val) {
  if (val === null || val === undefined || val === "") {
    return "Not Extracted";
  }
  return formatINR(val);
}
