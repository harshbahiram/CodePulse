import axios from "axios";

const api = axios.create({baseURL: import.meta.env.VITE_API_BASE_URL || "/api/v1", timeout: 15000});
export const healthAPI = {
  checkBackend: options => api.get("/health", options),
  checkDatabase: options => api.get("/health/db", options),
};
export default api;
