import React, { useEffect, useState } from "react";
import { getEmployees } from "../services/api";
import { formatINR } from "../components/Badge";

export default function Employees() {
  const [employees, setEmployees] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getEmployees()
      .then(setEmployees)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Employees Directory</h1>
        <p className="text-sm text-slate-500">
          Master dataset for Meridian Services Pvt Ltd ({employees.length} employees). E029 & E030 are Managers; E028 is Finance Head.
        </p>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="py-3 px-4">ID</th>
                <th className="py-3 px-4">Name</th>
                <th className="py-3 px-4">Department</th>
                <th className="py-3 px-4">Designation</th>
                <th className="py-3 px-4">Base City</th>
                <th className="py-3 px-4">Manager ID</th>
                <th className="py-3 px-4 text-right">Claims</th>
                <th className="py-3 px-4 text-right">Total Claimed</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={8} className="py-10 text-center text-slate-400">Loading employees...</td></tr>
              ) : (
                employees.map((e) => (
                  <tr key={e.employee_id} className="border-b border-slate-100 hover:bg-slate-50">
                    <td className="py-2.5 px-4 font-mono text-xs text-slate-600">{e.employee_id}</td>
                    <td className="py-2.5 px-4">
                      <div className="font-medium text-slate-800">{e.name}</div>
                      <div className="text-xs text-slate-400">{e.email}</div>
                    </td>
                    <td className="py-2.5 px-4 text-slate-600">{e.department}</td>
                    <td className="py-2.5 px-4 text-slate-600">{e.designation}</td>
                    <td className="py-2.5 px-4 text-slate-600">{e.base_city}</td>
                    <td className="py-2.5 px-4 font-mono text-xs text-slate-600">{e.manager_id || "—"}</td>
                    <td className="py-2.5 px-4 text-right text-slate-700">{e.claim_count}</td>
                    <td className="py-2.5 px-4 text-right font-medium text-slate-900">{formatINR(e.total_claimed)}</td>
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
