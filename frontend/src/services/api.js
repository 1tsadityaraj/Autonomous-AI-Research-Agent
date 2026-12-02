import axios from "axios";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";

export const ENABLE_DEMO_FALLBACK =
  String(import.meta.env.VITE_ENABLE_DEMO_FALLBACK ?? "true").toLowerCase() !== "false";

/**
 * Centralized Axios client configured from environment variables.
 * Never embeds API keys or database credentials.
 */
export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 20000,
  headers: {
    "Content-Type": "application/json",
    Accept: "application/json",
  },
});

/**
 * Normalize Axios or network errors into a consistent UI-friendly shape.
 */
export function normalizeApiError(error) {
  if (!error) {
    return {
      status: 0,
      message: "Unknown error occurred.",
      isNetworkError: false,
      isNotImplemented: false,
    };
  }

  const status = error.response?.status || 0;
  const detail =
    error.response?.data?.detail ||
    error.response?.data?.message ||
    error.message ||
    "Request failed";

  const isNetworkError = !error.response;
  const isNotImplemented = status === 404 || status === 405 || status === 501;

  return {
    status,
    message: typeof detail === "string" ? detail : JSON.stringify(detail),
    isNetworkError,
    isNotImplemented,
  };
}

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    error.normalized = normalizeApiError(error);
    return Promise.reject(error);
  }
);

/**
 * Probe /health and /health/db without throwing.
 */
export async function checkBackendHealth() {
  try {
    const healthRes = await apiClient.get("/health", { timeout: 5000 });
    let databaseConnected = false;
    try {
      const dbRes = await apiClient.get("/health/db", { timeout: 5000 });
      databaseConnected = dbRes.data?.database === "connected";
    } catch {
      databaseConnected = false;
    }
    return {
      reachable: healthRes.data?.status === "healthy",
      databaseConnected,
    };
  } catch {
    return {
      reachable: false,
      databaseConnected: false,
    };
  }
}
