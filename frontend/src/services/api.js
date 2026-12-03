import axios from "axios";

export const API_BASE_URL =
  import.meta.env?.VITE_API_BASE_URL || "http://localhost:8000/api/v1";

/**
 * Auth token hook placeholder.
 * Backend currently has no authentication mechanism; kept ready for future bearer token attachment.
 */
function getAccessToken() {
  return null;
}

/**
 * Centralized Axios client configured strictly via environment variables.
 * Never embeds API keys or database credentials.
 */
export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 25000,
  headers: {
    "Content-Type": "application/json",
    Accept: "application/json",
  },
});

apiClient.interceptors.request.use((config) => {
  const token = getAccessToken();
  if (token) {
    config.headers = config.headers || {};
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

function formatValidationDetail(detail) {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (typeof item === "string") return item;
        const field = Array.isArray(item?.loc) ? item.loc[item.loc.length - 1] : null;
        const msg = item?.msg || "Invalid value";
        return field ? `${field}: ${msg}` : msg;
      })
      .join("; ");
  }
  if (detail && typeof detail === "object") {
    return detail.message || detail.detail || "Validation error";
  }
  return null;
}

/**
 * Normalize HTTP and network errors into safe, consistent user-facing messages
 * without exposing stack traces or internal backend implementation details.
 */
export function normalizeApiError(error) {
  if (!error) {
    return {
      status: 0,
      errorCode: "unknown_error",
      message: "An unexpected error occurred.",
      isNetworkError: false,
      isTimeout: false,
    };
  }

  if (error.code === "ECONNABORTED" || /timeout/i.test(error.message || "")) {
    return {
      status: 0,
      errorCode: "request_timeout",
      message: "The request timed out while waiting for the server. Please try again.",
      isNetworkError: true,
      isTimeout: true,
    };
  }

  if (!error.response) {
    return {
      status: 0,
      errorCode: "network_error",
      message: "Unable to reach the backend API. Verify the FastAPI server is running.",
      isNetworkError: true,
      isTimeout: false,
    };
  }

  const status = error.response.status;
  const data = error.response.data || {};
  const errorCode = data.error_code || `http_${status}`;
  const rawDetail = formatValidationDetail(data.detail || data.message);

  let message = rawDetail;
  if (!message) {
    switch (status) {
      case 400:
        message = "Invalid request parameters. Please check your input.";
        break;
      case 401:
        message = "Authentication required to perform this action.";
        break;
      case 403:
        message = "You are not authorized to access this resource.";
        break;
      case 404:
        message = "The requested research resource was not found.";
        break;
      case 409:
        message = "Invalid state transition. Refresh the page and verify current status.";
        break;
      case 422:
        message = "Submitted data failed validation. Please verify required fields.";
        break;
      case 429:
        message = "Too many requests sent in a short time. Please wait before retrying.";
        break;
      default:
        message =
          status >= 500
            ? "The server encountered an internal error. Please try again shortly."
            : "Request could not be completed.";
    }
  } else if (status >= 500) {
    // Avoid exposing raw server tracebacks for 5xx responses.
    message = "The server encountered an internal error while processing your request.";
  }

  return {
    status,
    errorCode,
    message,
    isNetworkError: false,
    isTimeout: false,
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
 * Probe /health and /health/db cleanly without throwing.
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
