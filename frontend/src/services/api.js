import axios from "axios";

const ACCESS_TOKEN_KEY = "propertypulse_access_token";
const REFRESH_TOKEN_KEY = "propertypulse_refresh_token";

// Tokens live in localStorage as the single source of truth, read
// directly here rather than via store/authStore.js. That's deliberate:
// authStore.js needs this file (to make the login API call), so this
// file importing authStore.js back would create a circular import.
// Keeping token storage as plain functions any module can call — with
// no dependency on the zustand store — breaks that cycle.
export function getAccessToken() {
  return localStorage.getItem(ACCESS_TOKEN_KEY);
}

export function getRefreshToken() {
  return localStorage.getItem(REFRESH_TOKEN_KEY);
}

export function setTokens({ access, refresh }) {
  localStorage.setItem(ACCESS_TOKEN_KEY, access);
  if (refresh) {
    localStorage.setItem(REFRESH_TOKEN_KEY, refresh);
  }
}

export function clearTokens() {
  localStorage.removeItem(ACCESS_TOKEN_KEY);
  localStorage.removeItem(REFRESH_TOKEN_KEY);
}

const api = axios.create({
  // Set directly in the frontend container's environment by
  // docker-compose.yml; falls back to the same address for `npm run dev`
  // outside Docker.
  baseURL: import.meta.env.VITE_API_URL || "http://localhost:8000/api",
});

// Attaches the current access token to every outgoing request. Requests
// to the login/health endpoints don't need one — but sending a stale or
// missing Authorization header there is harmless (SIMPLE_JWT's views are
// AllowAny), so no special-casing is needed here.
api.interceptors.request.use((config) => {
  const token = getAccessToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Deduplicates concurrent refresh attempts: if several requests 401
// around the same moment (a page firing multiple API calls at once),
// they all await this ONE in-flight refresh instead of each independently
// calling /accounts/token/refresh/ — which, under SIMPLE_JWT's
// ROTATE_REFRESH_TOKENS=True (settings/base.py), would have each refresh
// call invalidate the token the next one tries to use.
let refreshRequest = null;

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    const isAuthEndpoint = originalRequest?.url?.includes("/accounts/token/");

    if (error.response?.status === 401 && !originalRequest._retry && !isAuthEndpoint) {
      originalRequest._retry = true;
      const refreshToken = getRefreshToken();

      if (!refreshToken) {
        clearTokens();
        window.location.href = "/login";
        return Promise.reject(error);
      }

      try {
        refreshRequest =
          refreshRequest ??
          axios.post(`${api.defaults.baseURL}/accounts/token/refresh/`, {
            refresh: refreshToken,
          });
        const { data } = await refreshRequest;

        setTokens({ access: data.access, refresh: data.refresh });
        originalRequest.headers.Authorization = `Bearer ${data.access}`;
        // Retries the ORIGINAL request (whatever it was) with the fresh
        // token, so the calling code that triggered this never sees the
        // 401 at all — the refresh is invisible to the rest of the app.
        return api(originalRequest);
      } catch (refreshError) {
        // The refresh token itself is expired/invalid (SIMPLE_JWT:
        // 1-day lifetime) — there's no way to recover silently, so the
        // session genuinely has to end.
        clearTokens();
        window.location.href = "/login";
        return Promise.reject(refreshError);
      } finally {
        refreshRequest = null;
      }
    }

    return Promise.reject(error);
  }
);

export default api;
