const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api';

// No authentication tokens are EVER stored in localStorage.
// Access & refresh tokens reside strictly in HttpOnly cookies set by the backend.
function getCookie(name) {
  if (typeof document === 'undefined') return null;
  const escaped = name.replace(/[-[\]{}()*+?.,\\^$|#\s]/g, '\\$&');
  const match = document.cookie.match(new RegExp(`(?:^|; )${escaped}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : null;
}

export function buildQuery(params = {}) {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== '') {
      sp.set(k, String(v));
    }
  });
  const s = sp.toString();
  return s ? `?${s}` : '';
}

export class ApiError extends Error {
  constructor(message, status, code, details) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

let refreshPromise = null;

async function attemptRefresh() {
  if (!refreshPromise) {
    refreshPromise = fetch(`${API_BASE}/auth/refresh`, {
      method: 'POST',
      credentials: 'include',
    })
      .then((res) => res.ok)
      .catch(() => false)
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
}

export async function apiRequest(
  path,
  { method = 'GET', body, params, isFormData = false, _retried = false } = {}
) {
  const url = `${API_BASE}${path}${buildQuery(params)}`;
  const headers = {};
  if (!isFormData && body !== undefined) {
    headers['Content-Type'] = 'application/json';
  }
  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method.toUpperCase())) {
    const csrf = getCookie('cc_csrf_token');
    if (csrf) {
      headers['X-CSRF-Token'] = csrf;
    }
  }

  const res = await fetch(url, {
    method,
    headers,
    credentials: 'include',
    body: body === undefined ? undefined : isFormData ? body : JSON.stringify(body),
  });

  // Transparently rotate expired short-lived access token via HttpOnly refresh cookie
  const skipRefreshPaths = ['/auth/login', '/auth/register', '/auth/refresh', '/auth/logout', '/auth/login/verify-2fa'];
  if (res.status === 401 && !_retried && !skipRefreshPaths.some((p) => path.startsWith(p))) {
    const refreshed = await attemptRefresh();
    if (refreshed) {
      return apiRequest(path, { method, body, params, isFormData, _retried: true });
    }
  }

  const isJson = (res.headers.get('content-type') || '').includes('application/json');
  const data = isJson ? await res.json() : null;

  if (!res.ok) {
    const message = data?.error || `Request failed (${res.status})`;
    throw new ApiError(message, res.status, data?.code, data?.details);
  }
  return data;
}

export const api = {
  get: (path, params) => apiRequest(path, { method: 'GET', params }),
  post: (path, body) => apiRequest(path, { method: 'POST', body }),
  put: (path, body) => apiRequest(path, { method: 'PUT', body }),
  delete: (path) => apiRequest(path, { method: 'DELETE' }),
  upload: (path, formData, method = 'POST') =>
    apiRequest(path, { method, body: formData, isFormData: true }),
};
