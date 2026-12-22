import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "/api",
  timeout: 60000,
});

export const getDashboard = () => api.get("/dashboard").then((r) => r.data);
export const getCompany = () => api.get("/company").then((r) => r.data);
export const getEmployees = () => api.get("/employees").then((r) => r.data);
export const getTrips = () => api.get("/trips").then((r) => r.data);
export const getClaims = (params = {}) => api.get("/claims", { params }).then((r) => r.data);
export const getClaim = (id) => api.get(`/claims/${id}`).then((r) => r.data);
export const updateClaim = (id, payload) => api.put(`/claims/${id}`, payload).then((r) => r.data);
export const createManualClaim = (payload) => api.post("/claims/manual", payload).then((r) => r.data);
export const deleteClaim = (id) => api.delete(`/claims/${id}`).then((r) => r.data);
export const approveClaim = (id, payload) => api.post(`/claims/${id}/approve`, payload).then((r) => r.data);

export const uploadReceipt = (formData, onUploadProgress) =>
  api.post("/claims/upload", formData, {
    headers: { "Content-Type": "multipart/form-data" },
    onUploadProgress,
  }).then((r) => r.data);

export const getPolicies = () => api.get("/policies").then((r) => r.data);
export const updatePolicy = (code, payload) => api.put(`/policies/${code}`, payload).then((r) => r.data);
export const rerunAllAudits = () => api.post("/policies/rerun-audits").then((r) => r.data);

export const getReportSummary = (params = {}) => api.get("/reports/summary", { params }).then((r) => r.data);
export const getCsvExportUrl = (params = {}) => {
  const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== "" && v != null)).toString();
  return `/api/reports/export/csv${qs ? `?${qs}` : ""}`;
};
export const getPdfExportUrl = (params = {}) => {
  const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== "" && v != null)).toString();
  return `/api/reports/export/pdf${qs ? `?${qs}` : ""}`;
};

export default api;
