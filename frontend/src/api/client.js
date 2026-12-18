const BASE_URL = import.meta.env.VITE_API_BASE_URL;

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

// Called when a request that carried a login token is refused *because of the
// token* (expired, or invalidated by a password change). Registered once in
// main.js, so every page handles an expired session the same way.
let sessionExpiredHandler = null;
export function onSessionExpired(handler) {
  sessionExpiredHandler = handler;
}

// FastAPI sends `detail` as a string for our own errors but as a list of
// objects for request-validation errors (e.g. a too-short password).
function messageFrom(payload, status) {
  const detail = payload?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const messages = detail.map((d) => d.msg?.replace(/^Value error, /, "")).filter(Boolean);
    if (messages.length) return messages.join(" ");
  }
  return `Request failed (${status})`;
}

async function request(path, { method = "GET", body, token, headers: extraHeaders } = {}) {
  const headers = { "Content-Type": "application/json", ...extraHeaders };
  if (token) headers.Authorization = `Bearer ${token}`;

  const res = await fetch(`${BASE_URL}${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });

  if (!res.ok) {
    // A 401 *with* a Bearer challenge is about the token. A plain 401 (wrong
    // current password, wrong login code) is not, and must not log anyone out.
    if (res.status === 401 && token && res.headers.get("WWW-Authenticate")) {
      sessionExpiredHandler?.();
    }
    const payload = await res.json().catch(() => null);
    throw new ApiError(messageFrom(payload, res.status), res.status);
  }
  return res;
}

// A full URL for an API path, for places that can't go through apiFetch (a
// <video src> can't send the login token, so the API hands it a signed link).
export function apiUrl(path) {
  return `${BASE_URL}${path}`;
}

export async function apiFetch(path, options) {
  const res = await request(path, options);
  if (res.status === 204) return null;
  return res.json();
}

// For file downloads (the personal-data export): returns the file and the name
// the server suggested for it.
export async function apiDownload(path, options) {
  const res = await request(path, options);
  const disposition = res.headers.get("Content-Disposition") ?? "";
  const filename = /filename="([^"]+)"/.exec(disposition)?.[1] ?? "download";
  return { blob: await res.blob(), filename };
}
