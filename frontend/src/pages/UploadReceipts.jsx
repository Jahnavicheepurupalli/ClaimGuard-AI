import React, { useEffect, useState, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { UploadCloud, FileText, AlertCircle, CheckCircle2, Plus } from "lucide-react";
import { getEmployees, getTrips, uploadReceipt, createManualClaim } from "../services/api";

export default function UploadReceipts() {
  const navigate = useNavigate();
  const fileInputRef = useRef(null);
  const [employees, setEmployees] = useState([]);
  const [trips, setTrips] = useState([]);
  const [mode, setMode] = useState("upload"); // upload | manual

  const [employeeId, setEmployeeId] = useState("E001");
  const [expenseDate, setExpenseDate] = useState("");
  const [tripCode, setTripCode] = useState("");
  const [businessPurpose, setBusinessPurpose] = useState("");
  const [multilingualNotes, setMultilingualNotes] = useState("");

  const [files, setFiles] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState("");
  const [results, setResults] = useState([]);

  // Manual entry fields
  const [vendorName, setVendorName] = useState("");
  const [city, setCity] = useState("Hyderabad");
  const [category, setCategory] = useState("Meals");
  const [totalAmount, setTotalAmount] = useState("");
  const [billNumber, setBillNumber] = useState("");

  useEffect(() => {
    getEmployees().then(setEmployees).catch(() => {});
    getTrips().then(setTrips).catch(() => {});
  }, []);

  const handleFileChange = (e) => {
    const selected = Array.from(e.target.files || []);
    setFiles((prev) => [...prev, ...selected]);
    setError("");
  };

  const handleDrop = (e) => {
    e.preventDefault();
    const dropped = Array.from(e.dataTransfer.files || []);
    setFiles((prev) => [...prev, ...dropped]);
    setError("");
  };

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!files.length) {
      setError("Please select at least one receipt image (JPG/PNG) or PDF.");
      return;
    }
    setUploading(true);
    setError("");
    setResults([]);
    const uploaded = [];
    try {
      for (let i = 0; i < files.length; i++) {
        const fd = new FormData();
        fd.append("file", files[i]);
        fd.append("employee_id", employeeId);
        if (expenseDate) fd.append("expense_date", expenseDate);
        if (tripCode) fd.append("trip_project_code", tripCode);
        if (businessPurpose) fd.append("business_purpose", businessPurpose);
        if (multilingualNotes) fd.append("multilingual_notes", multilingualNotes);

        const claim = await uploadReceipt(fd, (ev) => {
          if (ev.total) {
            setProgress(Math.round(((i + ev.loaded / ev.total) / files.length) * 100));
          }
        });
        uploaded.push(claim);
      }
      setResults(uploaded);
      setFiles([]);
      setProgress(100);
    } catch (err) {
      setError(err.response?.data?.detail || "Upload or AI extraction failed. Please check the file and try again.");
    } finally {
      setUploading(false);
    }
  };

  const handleManualSubmit = async (e) => {
    e.preventDefault();
    setUploading(true);
    setError("");
    try {
      const claim = await createManualClaim({
        employee_id: employeeId,
        trip_project_code: tripCode || null,
        business_purpose: businessPurpose || null,
        multilingual_notes: multilingualNotes || null,
        vendor_name: vendorName || null,
        bill_number: billNumber || null,
        expense_date: expenseDate || null,
        city,
        category,
        total_amount: totalAmount ? Number(totalAmount) : null,
        has_receipt: false,
        confirm_and_audit: true,
      });
      navigate(`/claims/${claim.id}`);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to create claim.");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Upload Receipts</h1>
        <p className="text-sm text-slate-500">
          Supports English, Hindi, Telugu & mixed-language receipts (JPG, JPEG, PNG, PDF).
        </p>
      </div>

      {/* Mode Switch */}
      <div className="inline-flex bg-white border border-slate-200 rounded-lg p-1">
        <button
          onClick={() => setMode("upload")}
          className={`px-4 py-2 rounded-md text-sm font-medium ${mode === "upload" ? "bg-navy-800 text-white" : "text-slate-600 hover:bg-slate-100"}`}
        >
          Upload Receipt (AI Extraction)
        </button>
        <button
          onClick={() => setMode("manual")}
          className={`px-4 py-2 rounded-md text-sm font-medium ${mode === "manual" ? "bg-navy-800 text-white" : "text-slate-600 hover:bg-slate-100"}`}
        >
          Manual / No-Receipt Entry
        </button>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 rounded-xl p-4 flex items-start gap-2 text-sm">
          <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={mode === "upload" ? handleUpload : handleManualSubmit} className="bg-white border border-slate-200 rounded-xl p-6 space-y-5">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Employee *</label>
            <select
              value={employeeId}
              onChange={(e) => setEmployeeId(e.target.value)}
              className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none"
            >
              {employees.map((emp) => (
                <option key={emp.employee_id} value={emp.employee_id}>
                  {emp.employee_id} — {emp.name} ({emp.department})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Trip / Project / Client</label>
            <select
              value={tripCode}
              onChange={(e) => setTripCode(e.target.value)}
              className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none"
            >
              <option value="">-- Optional reference --</option>
              {trips.map((t) => (
                <option key={t.code} value={t.code}>
                  {t.code} — {t.name} ({t.city})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Expense Date (if known)</label>
            <input
              type="date"
              value={expenseDate}
              onChange={(e) => setExpenseDate(e.target.value)}
              className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Business Purpose</label>
            <input
              type="text"
              value={businessPurpose}
              onChange={(e) => setBusinessPurpose(e.target.value)}
              placeholder="e.g., Client dinner during workshop"
              className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Multilingual Notes (English / हिंदी / తెలుగు)</label>
          <textarea
            rows={2}
            value={multilingualNotes}
            onChange={(e) => setMultilingualNotes(e.target.value)}
            placeholder="Optional notes in English, Hindi, or Telugu..."
            className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none"
          />
        </div>

        {mode === "upload" ? (
          <>
            <div
              onDragOver={(e) => e.preventDefault()}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              className="border-2 border-dashed border-slate-300 hover:border-blue-500 rounded-xl p-10 text-center cursor-pointer transition-colors bg-slate-50"
            >
              <UploadCloud className="w-10 h-10 text-blue-600 mx-auto mb-3" />
              <p className="text-sm font-medium text-slate-700">
                Drag & drop receipt images or PDFs here, or click to browse
              </p>
              <p className="text-xs text-slate-400 mt-1">JPG, JPEG, PNG, PDF · Max 15 MB each</p>
              <input
                ref={fileInputRef}
                type="file"
                multiple
                accept=".jpg,.jpeg,.png,.pdf"
                onChange={handleFileChange}
                className="hidden"
              />
            </div>

            {files.length > 0 && (
              <div className="space-y-2">
                {files.map((f, idx) => (
                  <div key={idx} className="flex items-center justify-between bg-slate-50 border border-slate-200 rounded-lg px-3 py-2 text-sm">
                    <div className="flex items-center gap-2 truncate">
                      <FileText className="w-4 h-4 text-blue-600 shrink-0" />
                      <span className="truncate font-medium text-slate-700">{f.name}</span>
                      <span className="text-xs text-slate-400">({(f.size / 1024).toFixed(1)} KB)</span>
                    </div>
                    <button
                      type="button"
                      onClick={() => setFiles(files.filter((_, i) => i !== idx))}
                      className="text-xs text-red-600 hover:underline"
                    >
                      Remove
                    </button>
                  </div>
                ))}
              </div>
            )}

            {uploading && (
              <div className="space-y-1">
                <div className="flex justify-between text-xs text-slate-600">
                  <span>Extracting receipt data & running policy checks...</span>
                  <span>{progress}%</span>
                </div>
                <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
                  <div className="h-full bg-blue-600 transition-all" style={{ width: `${progress}%` }} />
                </div>
              </div>
            )}
          </>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2 border-t border-slate-200">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Vendor Name</label>
              <input value={vendorName} onChange={(e) => setVendorName(e.target.value)} className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Bill Number</label>
              <input value={billNumber} onChange={(e) => setBillNumber(e.target.value)} className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">City</label>
              <input value={city} onChange={(e) => setCity(e.target.value)} className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Category</label>
              <select value={category} onChange={(e) => setCategory(e.target.value)} className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm">
                <option>Meals</option>
                <option>Hotel</option>
                <option>Client Meals</option>
                <option>Local Travel</option>
                <option>Intercity Travel</option>
                <option>Laundry</option>
                <option>Other</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Total Amount (INR)</label>
              <input type="number" step="0.01" value={totalAmount} onChange={(e) => setTotalAmount(e.target.value)} className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm" />
            </div>
          </div>
        )}

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={uploading}
            className="inline-flex items-center gap-2 bg-navy-800 hover:bg-navy-900 disabled:opacity-60 text-white px-5 py-2.5 rounded-lg text-sm font-medium transition-colors"
          >
            {mode === "upload" ? <UploadCloud className="w-4 h-4" /> : <Plus className="w-4 h-4" />}
            {uploading ? "Processing..." : mode === "upload" ? "Upload & Extract" : "Create & Audit Claim"}
          </button>
        </div>
      </form>

      {results.length > 0 && (
        <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-5 space-y-3">
          <div className="flex items-center gap-2 text-emerald-800 font-semibold text-sm">
            <CheckCircle2 className="w-5 h-5" />
            Processed {results.length} receipt(s) successfully
          </div>
          {results.map((r) => (
            <div key={r.id} className="flex items-center justify-between bg-white border border-emerald-100 rounded-lg px-4 py-2.5 text-sm">
              <div>
                <span className="font-mono text-xs text-slate-500 mr-2">{r.claim_number}</span>
                <span className="font-medium text-slate-800">{r.vendor_name || "Vendor pending review"}</span>
                <span className="ml-2 text-xs text-slate-500">({r.overall_audit_outcome})</span>
              </div>
              <button
                onClick={() => navigate(`/claims/${r.id}`)}
                className="text-blue-600 hover:underline font-medium text-xs"
              >
                Review & Edit →
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
