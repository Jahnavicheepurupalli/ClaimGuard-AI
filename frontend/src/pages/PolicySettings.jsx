import React, { useEffect, useState } from "react";
import { RefreshCw, Save } from "lucide-react";
import { getPolicies, updatePolicy, rerunAllAudits } from "../services/api";

export default function PolicySettings() {
  const [policies, setPolicies] = useState([]);
  const [drafts, setDrafts] = useState({});
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [rerunning, setRerunning] = useState(false);

  const load = () => {
    getPolicies().then((data) => {
      setPolicies(data);
      const d = {};
      data.forEach((p) => {
        d[p.code] = { is_enabled: p.is_enabled, parameters: JSON.stringify(p.parameters, null, 2) };
      });
      setDrafts(d);
    });
  };

  useEffect(() => {
    load();
  }, []);

  const handleSave = async (code) => {
    setErr("");
    setMsg("");
    try {
      const parsedParams = JSON.parse(drafts[code].parameters);
      await updatePolicy(code, {
        is_enabled: drafts[code].is_enabled,
        parameters: parsedParams,
      });
      setMsg(`Policy ${code} updated in database.`);
      load();
    } catch (e) {
      setErr(`Failed to update ${code}: invalid JSON or server error.`);
    }
  };

  const handleRerun = async () => {
    setRerunning(true);
    setErr("");
    setMsg("");
    try {
      const res = await rerunAllAudits();
      setMsg(`Successfully re-audited ${res.re_audited_claims} claim(s) using latest policy limits.`);
    } catch {
      setErr("Failed to rerun audits.");
    } finally {
      setRerunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Policy Settings (P1–P12)</h1>
          <p className="text-sm text-slate-500">
            Edit company policy limits without changing source code and rerun audits on all saved claims.
          </p>
        </div>
        <button
          onClick={handleRerun}
          disabled={rerunning}
          className="inline-flex items-center gap-2 bg-navy-800 hover:bg-navy-900 disabled:opacity-60 text-white px-4 py-2.5 rounded-lg text-sm font-medium"
        >
          <RefreshCw className={`w-4 h-4 ${rerunning ? "animate-spin" : ""}`} />
          Rerun All Audits
        </button>
      </div>

      {msg && <div className="bg-emerald-50 border border-emerald-200 text-emerald-700 rounded-lg p-3 text-sm">{msg}</div>}
      {err && <div className="bg-red-50 border border-red-200 text-red-700 rounded-lg p-3 text-sm">{err}</div>}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {policies.map((p) => (
          <div key={p.code} className="bg-white border border-slate-200 rounded-xl p-5 flex flex-col gap-3">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs font-bold bg-blue-50 text-blue-700 px-2 py-0.5 rounded">{p.code}</span>
                  <h2 className="font-semibold text-slate-900 text-sm">{p.name}</h2>
                  <span className="text-[11px] text-slate-400">v{p.version}</span>
                </div>
                <p className="text-xs text-slate-500 mt-1">{p.description}</p>
              </div>
              <label className="flex items-center gap-1.5 text-xs font-medium text-slate-700 shrink-0">
                <input
                  type="checkbox"
                  checked={drafts[p.code]?.is_enabled ?? p.is_enabled}
                  onChange={(e) =>
                    setDrafts({ ...drafts, [p.code]: { ...drafts[p.code], is_enabled: e.target.checked } })
                  }
                />
                Enabled
              </label>
            </div>
            <textarea
              rows={4}
              value={drafts[p.code]?.parameters ?? ""}
              onChange={(e) =>
                setDrafts({ ...drafts, [p.code]: { ...drafts[p.code], parameters: e.target.value } })
              }
              className="w-full font-mono text-xs border border-slate-300 rounded-lg p-2.5 bg-slate-50"
            />
            <div className="flex justify-end">
              <button
                onClick={() => handleSave(p.code)}
                className="inline-flex items-center gap-1.5 bg-slate-900 hover:bg-slate-800 text-white px-3 py-1.5 rounded-lg text-xs font-medium"
              >
                <Save className="w-3.5 h-3.5" /> Save {p.code}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
