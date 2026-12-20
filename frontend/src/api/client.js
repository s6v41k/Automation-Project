import { i18n } from "../i18n";
import { SERVER_ERRORS, SERVER_ERROR_PATTERNS } from "../i18n/serverErrors";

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

// The server writes its messages in English; show the ones a customer can run into in the interface language.
function localized(text) {
  const { t, te, locale } = i18n.global;
  if (locale.value === "en") return text;
  const key = SERVER_ERRORS[text];
  if (key && te(key)) return t(key);
  for (const [pattern, patternKey, names] of SERVER_ERROR_PATTERNS) {
    const match = pattern.exec(text);
    if (match && te(patternKey)) return t(patternKey, Object.fromEntries(names.map((name, i) => [name, match[i + 1]])));
  }
  return text;
}

// FastAPI sends `detail` as a string for our own errors but as a list of
// objects for request-validation errors (e.g. a too-short password).
function messageFrom(payload, status) {
  const detail = payload?.detail;
  if (typeof detail === "string") return localized(detail);
  if (Array.isArray(detail)) {
    const messages = detail.map((d) => localized(d.msg?.replace(/^Value error, /, "") ?? "")).filter(Boolean);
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
