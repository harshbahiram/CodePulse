import axios from "axios";

const remote = import.meta.env.VITE_API_BASE_URL || "/api/v1";
// Vite proxies the API on the page origin so the refresh cookie is same-site.
export const apiBase = import.meta.env.DEV ? "/api/v1" : remote;
const api = axios.create({baseURL: apiBase, timeout: 20000, withCredentials: true});
let access = null;
let refreshRequest;
let epoch = 0;

export function setAccess(value) { epoch++; access = value; }
export function refreshAccess() {
  if (!refreshRequest) {
    const version = epoch;
    refreshRequest = api.post("/auth/refresh").then(({data}) => {
      if (version === epoch) access = data.access_token;
      return access;
    }).finally(() => { refreshRequest = undefined; });
  }
  return refreshRequest;
}
api.interceptors.request.use(config => {
  config.sessionEpoch = epoch;
  if (access) config.headers.Authorization = "Bearer " + access;
  return config;
});
api.interceptors.response.use(r => r, async error => {
  const config = error.config;
  if (error.response?.status !== 401 || !config || config._retried || config.sessionEpoch !== epoch || !access ||
      ["/auth/login", "/auth/register", "/auth/logout", "/auth/refresh"].includes(config.url)) throw error;
  config._retried = true;
  try {
    if (config.headers.Authorization === "Bearer " + access) await refreshAccess();
  } catch (err) {
    if (err.response?.status === 401 && config.sessionEpoch === epoch) {
      setAccess(null);
      window.dispatchEvent(new Event("codepulse:signout"));
    }
    throw err;
  }
  if (config.sessionEpoch !== epoch) throw error;
  return api.request(config);
});
export const healthAPI = {
  checkBackend: options => api.get("/health", options),
  checkDatabase: options => api.get("/health/db", options),
};
export function errorMessage(error, fallback = "Request failed. Please try again.") {
  const detail = error.response?.data?.detail;
  return typeof detail === "string" ? detail : fallback;
}
export default api;
