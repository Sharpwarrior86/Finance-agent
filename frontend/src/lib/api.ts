import axios from "axios";

const api = axios.create({
  baseURL: "http://localhost:8000/api",
  headers: {
    "Content-Type": "application/json",
  },
});

export const fetchStats = async () => {
  const response = await api.get("/stats");
  return response.data;
};

export const fetchAuditLogs = async (limit = 50) => {
  const response = await api.get(`/audit-logs?limit=${limit}`);
  return response.data.logs || [];
};

export const fetchEscalated = async () => {
  const response = await api.get("/escalated");
  return response.data.escalations || [];
};

export const resolveEscalation = async (invoiceId: string) => {
  const response = await api.post(`/escalated/${invoiceId}/resolve`);
  return response.data;
};

export const processInvoices = async (
  source: string,
  dryRun: boolean,
  onProgress?: (progress: number) => void
) => {
  // We don't actually have a stream for progress from this API,
  // but we can simulate it with a toast or UI state in the caller
  const response = await api.post("/process-invoices", {
    source,
    dry_run: dryRun,
  });
  return response.data;
};

export default api;
