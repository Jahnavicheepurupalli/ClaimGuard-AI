import React, { useEffect, useState } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import { ArrowLeft, Save, CheckCircle2, XCircle, AlertTriangle, FileText } from "lucide-react";
import { getClaim, updateClaim, approveClaim, getTrips } from "../services/api";
import { AuditBadge, ApprovalBadge, formatINR, formatINRNullable } from "../components/Badge";

export default function ClaimDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [claim, setClaim] = useState(null);
  const [trips, setTrips] = useState([]);
  const [form, setForm] = useState({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [note, setNote] = useState("");

  const load = () => {
    setLoading(true);
    getClaim(id)
      .then((c) => {
        setClaim(c);
        setForm({
          vendor_name: c.vendor_name || "",
          bill_number: c.bill_number || "",
          expense_date: c.expense_date || "",
          city: c.city || "",
          category: c.category || "",
          subcategory: c.subcategory || "",
          subtotal: c.subtotal ?? "",
          gst_amount: c.gst_amount ?? "",
          total_amount: c.total_amount ?? "",
          trip_project_code: c.trip_project_code || "",
          business_purpose: c.business_purpose || "",
          num_nights: c.num_nights ?? "",
          includes_breakfast: Boolean(c.includes_breakfast),
          hotel_has_company_gstin: Boolean(c.hotel_has_company_gstin),
          hotel_has_employee_name: Boolean(c.hotel_has_employee_name),
          travel_class: c.travel_class || "",
          prior_approval_ref: c.prior_approval_ref || "",
          attendee_count: c.attendee_count ?? "",
          attendee_names: c.attendee_names || "",
          meal_type: c.meal_type || "",
        });
      })
      .catch(() => setErr("Claim not found."))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    getTrips().then(setTrips).catch(() => {});
  }, [id]);

  const handleSave = async (confirm = true) => {
    setSaving(true);
    setErr("");
    setMsg("");
    try {
      const payload = {
        ...form,
        subtotal: form.subtotal === "" ? null : Number(form.subtotal),
        gst_amount: form.gst_amount === "" ? null : Number(form.gst_amount),
        total_amount: form.total_amount === "" ? null : Number(form.total_amount),
        num_nights: form.num_nights === "" ? null : Number(form.num_nights),
        attendee_count: form.attendee_count === "" ? null : Number(form.attendee_count),
        expense_date: form.expense_date || null,
        trip_project_code: form.trip_project_code || null,
        confirm_and_audit: confirm,
      };
      const updated = await updateClaim(id, payload);
      setClaim(updated);
      setMsg("Changes saved and policy audit re-executed.");
    } catch (e) {
      setErr(e.response?.data?.detail || "Failed to save changes.");
    } finally {
      setSaving(false);
    }
  };

  const handleApproval = async (action, stage = "Manager") => {
    setErr("");
    setMsg("");
    if ((action === "Reject" || action === "Request Info") && !note.trim()) {
      setErr(`Please provide a note before performing '${action}'.`);
      return;
    }
    try {
      const updated = await approveClaim(id, {
        action,
        stage,
        actor_name: stage === "Finance Head" ? "Rahul Verghese (Finance Head)" : "Manager Reviewer",
        note: note.trim() || undefined,
      });
      setClaim(updated);
      setNote("");
      setMsg(`Action '${action}' (${stage}) recorded.`);
    } catch (e) {
      setErr(e.response?.data?.detail || "Approval action failed.");
    }
  };

  if (loading) return <div className="py-12 text-center text-sm text-slate-500">Loading claim...</div>;
  if (!claim) return <div className="py-12 text-center text-sm text-red-600">{err || "Claim not found."}</div>;

  const firstFile = claim.receipt_files?.[0];
  const isImage = firstFile && firstFile.content_type?.startsWith("image/");

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Link to="/claims" className="p-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50">
            <ArrowLeft className="w-4 h-4 text-slate-600" />
          </Link>
          <div>
            <h1 className="text-xl font-bold text-slate-900 flex items-center gap-2">
              <span className="font-mono">{claim.claim_number}</span>
              <AuditBadge status={claim.overall_audit_outcome} />
              <ApprovalBadge status={claim.approval_status} />
            </h1>
            <p className="text-xs text-slate-500 mt-0.5">
              {claim.employee_name} ({claim.employee_id}) · {claim.department} · Submitted {claim.submission_date}
            </p>
          </div>
        </div>
        <div className="text-right">
          <div className="text-xs text-slate-500">Eligible / Claimed</div>
          <div className="text-lg font-bold text-slate-900">
            <span className="text-emerald-700">{claim.total_amount == null ? "Pending" : formatINR(claim.eligible_amount)}</span>{" "}
            <span className="text-slate-400 font-normal text-sm">/ {formatINRNullable(claim.total_amount)}</span>
          </div>
        </div>
      </div>

      {msg && <div className="bg-emerald-50 border border-emerald-200 text-emerald-700 rounded-lg p-3 text-sm">{msg}</div>}
      {err && <div className="bg-red-50 border border-red-200 text-red-700 rounded-lg p-3 text-sm">{err}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left: Receipt Preview + Raw OCR */}
        <div className="space-y-4">
          <div className="bg-white border border-slate-200 rounded-xl p-4">
            <h2 className="text-sm font-semibold text-slate-800 mb-3 flex items-center gap-2">
              <FileText className="w-4 h-4 text-blue-600" /> Original Receipt
            </h2>
            {firstFile ? (
              isImage ? (
                <img src={firstFile.url} alt={firstFile.original_filename} className="w-full max-h-[480px] object-contain rounded-lg border border-slate-100 bg-slate-50" />
              ) : (
                <div className="p-6 bg-slate-50 rounded-lg border border-slate-200 text-center">
                  <p className="text-sm font-medium text-slate-700 mb-2">{firstFile.original_filename}</p>
                  <a href={firstFile.url} target="_blank" rel="noreferrer" className="text-sm text-blue-600 hover:underline">
                    Open PDF in new tab →
                  </a>
                </div>
              )
            ) : (
              <div className="p-8 bg-slate-50 rounded-lg border border-dashed border-slate-300 text-center text-sm text-slate-500">
                No receipt file attached (No-receipt claim).
              </div>
            )}
          </div>

          {claim.extracted_data && (
            <div className="bg-white border border-slate-200 rounded-xl p-4 space-y-2">
              <div className="flex justify-between items-center">
                <h3 className="text-sm font-semibold text-slate-800">Extraction Info</h3>
                <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-600 font-mono">
                  {claim.extracted_data.extraction_method || "manual"}
                </span>
              </div>
              {claim.extracted_data.extraction_warnings?.length > 0 && (
                <ul className="text-xs text-amber-700 bg-amber-50 border border-amber-200 rounded-lg p-2.5 list-disc list-inside space-y-1">
                  {claim.extracted_data.extraction_warnings.map((w, i) => <li key={i}>{w}</li>)}
                </ul>
              )}
              {claim.extracted_data.raw_ocr_text && (
                <details className="text-xs">
                  <summary className="cursor-pointer text-slate-500 hover:text-slate-700">View raw extracted text</summary>
                  <pre className="mt-2 p-2.5 bg-slate-50 rounded border border-slate-200 whitespace-pre-wrap max-h-48 overflow-y-auto text-[11px] text-slate-700">
                    {claim.extracted_data.raw_ocr_text}
                  </pre>
                </details>
              )}
            </div>
          )}
        </div>

        {/* Right: Editable Extracted Fields */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-800">Review & Edit Extracted Details</h2>
            <button
              onClick={() => handleSave(true)}
              disabled={saving}
              className="inline-flex items-center gap-1.5 bg-navy-800 hover:bg-navy-900 disabled:opacity-60 text-white px-3.5 py-1.5 rounded-lg text-xs font-medium"
            >
              <Save className="w-3.5 h-3.5" />
              {saving ? "Saving..." : "Confirm & Re-Audit"}
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
            <div>
              <label className="block text-xs text-slate-500 mb-1">Vendor Name</label>
              <input value={form.vendor_name} onChange={(e) => setForm({ ...form, vendor_name: e.target.value })} className="w-full border border-slate-300 rounded-lg px-2.5 py-1.5" />
            </div>
            <div>
              <label className="block text-xs text-slate-500 mb-1">Bill Number</label>
              <input value={form.bill_number} onChange={(e) => setForm({ ...form, bill_number: e.target.value })} className="w-full border border-slate-300 rounded-lg px-2.5 py-1.5" />
            </div>
            <div>
              <label className="block text-xs text-slate-500 mb-1">Expense Date</label>
              <input type="date" value={form.expense_date} onChange={(e) => setForm({ ...form, expense_date: e.target.value })} className="w-full border border-slate-300 rounded-lg px-2.5 py-1.5" />
            </div>
            <div>
              <label className="block text-xs text-slate-500 mb-1">City (Tier {claim.city_tier || 3})</label>
              <input value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} className="w-full border border-slate-300 rounded-lg px-2.5 py-1.5" />
            </div>
            <div>
              <label className="block text-xs text-slate-500 mb-1">Category</label>
              <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} className="w-full border border-slate-300 rounded-lg px-2.5 py-1.5">
                <option value="">-- Select --</option>
                <option>Hotel</option>
                <option>Meals</option>
                <option>Client Meals</option>
                <option>Local Travel</option>
                <option>Cab</option>
                <option>Intercity Travel</option>
                <option>Laundry</option>
                <option>Other</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-slate-500 mb-1">Trip / Project Ref</label>
              <select value={form.trip_project_code} onChange={(e) => setForm({ ...form, trip_project_code: e.target.value })} className="w-full border border-slate-300 rounded-lg px-2.5 py-1.5">
                <option value="">-- None --</option>
                {trips.map((t) => <option key={t.code} value={t.code}>{t.code} — {t.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs text-slate-500 mb-1">Subtotal (excl. GST)</label>
              <input type="number" step="0.01" value={form.subtotal} onChange={(e) => setForm({ ...form, subtotal: e.target.value })} className="w-full border border-slate-300 rounded-lg px-2.5 py-1.5" />
            </div>
            <div>
              <label className="block text-xs text-slate-500 mb-1">GST Amount</label>
              <input type="number" step="0.01" value={form.gst_amount} onChange={(e) => setForm({ ...form, gst_amount: e.target.value })} className="w-full border border-slate-300 rounded-lg px-2.5 py-1.5" />
            </div>
            <div>
              <label className="block text-xs text-slate-500 mb-1">Total Amount (incl. GST)</label>
              <input type="number" step="0.01" value={form.total_amount} onChange={(e) => setForm({ ...form, total_amount: e.target.value })} className="w-full border border-slate-300 rounded-lg px-2.5 py-1.5 font-semibold" />
            </div>
            <div>
              <label className="block text-xs text-slate-500 mb-1">Travel Class / Meal Type</label>
              <input value={form.travel_class || form.meal_type} onChange={(e) => setForm({ ...form, travel_class: e.target.value })} placeholder="Economy / 2nd AC / Breakfast" className="w-full border border-slate-300 rounded-lg px-2.5 py-1.5" />
            </div>
            <div className="sm:col-span-2">
              <label className="block text-xs text-slate-500 mb-1">Business Purpose</label>
              <input value={form.business_purpose} onChange={(e) => setForm({ ...form, business_purpose: e.target.value })} className="w-full border border-slate-300 rounded-lg px-2.5 py-1.5" />
            </div>
            <div className="sm:col-span-2 flex flex-wrap gap-4 pt-1 text-xs">
              <label className="flex items-center gap-1.5">
                <input type="checkbox" checked={form.hotel_has_company_gstin} onChange={(e) => setForm({ ...form, hotel_has_company_gstin: e.target.checked })} />
                Hotel has Company GSTIN
              </label>
              <label className="flex items-center gap-1.5">
                <input type="checkbox" checked={form.hotel_has_employee_name} onChange={(e) => setForm({ ...form, hotel_has_employee_name: e.target.checked })} />
                Hotel has Employee Name
              </label>
              <label className="flex items-center gap-1.5">
                <input type="checkbox" checked={form.includes_breakfast} onChange={(e) => setForm({ ...form, includes_breakfast: e.target.checked })} />
                Breakfast Included
              </label>
            </div>
          </div>
        </div>
      </div>

      {/* Audit Results */}
      <div className="bg-white border border-slate-200 rounded-xl p-5">
        <h2 className="text-base font-semibold text-slate-900 mb-3">Policy Audit Results (P1–P12)</h2>
        <div className="space-y-2.5">
          {(claim.audit_results || []).map((ar) => (
            <div key={ar.id} className="border border-slate-200 rounded-lg p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs font-bold bg-slate-100 text-slate-700 px-2 py-0.5 rounded">
                    {ar.policy_reference}
                  </span>
                  <AuditBadge status={ar.status} />
                </div>
                <p className="text-sm text-slate-700 mt-1">{ar.reason}</p>
                {ar.recommended_action && (
                  <p className="text-xs text-slate-500 mt-0.5">Recommended: {ar.recommended_action}</p>
                )}
              </div>
              {ar.excess_amount > 0 && (
                <div className="text-right shrink-0">
                  <div className="text-xs text-slate-400">Excess</div>
                  <div className="text-sm font-bold text-red-600">{formatINR(ar.excess_amount)}</div>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Approval Panel */}
      <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-slate-900">Finance Review & Approval</h2>
          {claim.requires_finance_head && (
            <span className="text-xs font-semibold bg-orange-50 text-orange-700 border border-orange-200 px-2.5 py-1 rounded-full">
              Finance Head Approval Required (&gt; ₹25,000/month)
            </span>
          )}
        </div>
        <textarea
          rows={2}
          value={note}
          onChange={(e) => setNote(e.target.value)}
          placeholder="Add reviewer note (required when rejecting or requesting additional information)..."
          className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm"
        />
        <div className="flex flex-wrap gap-3">
          <button
            onClick={() => handleApproval("Approve", claim.approval_status === "Pending Finance Head" ? "Finance Head" : "Manager")}
            className="inline-flex items-center gap-1.5 bg-emerald-600 hover:bg-emerald-700 text-white px-4 py-2 rounded-lg text-sm font-medium"
          >
            <CheckCircle2 className="w-4 h-4" />
            {claim.approval_status === "Pending Finance Head" ? "Approve (Finance Head)" : "Approve (Manager)"}
          </button>
          <button
            onClick={() => handleApproval("Request Info", "Manager")}
            className="inline-flex items-center gap-1.5 bg-amber-500 hover:bg-amber-600 text-white px-4 py-2 rounded-lg text-sm font-medium"
          >
            <AlertTriangle className="w-4 h-4" /> Request Info
          </button>
          <button
            onClick={() => handleApproval("Reject", "Manager")}
            className="inline-flex items-center gap-1.5 bg-red-600 hover:bg-red-700 text-white px-4 py-2 rounded-lg text-sm font-medium"
          >
            <XCircle className="w-4 h-4" /> Reject
          </button>
        </div>

        {claim.approval_history?.length > 0 && (
          <div className="pt-3 border-t border-slate-100">
            <h3 className="text-xs font-semibold text-slate-500 uppercase mb-2">Approval History</h3>
            <div className="space-y-2">
              {claim.approval_history.map((h) => (
                <div key={h.id} className="text-xs text-slate-600 flex justify-between">
                  <span>
                    <b>{h.actor_name}</b> — {h.action} ({h.stage}) {h.note ? `· "${h.note}"` : ""}
                  </span>
                  <span className="text-slate-400">{h.new_status}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
