// Thin fetch wrapper: JSON in/out, CSRF header, readable errors.

let csrfToken = "";
let onUnauthorized = () => {};

export class ApiError extends Error {
  constructor(message, status, field) { super(message); this.status = status; this.field = field; }
}

export const setCsrf = (token) => { csrfToken = token || csrfToken; };
export const setUnauthorizedHandler = (fn) => { onUnauthorized = fn; };

async function send(method, url, body, retried = false) {
  let response;
  try {
    response = await fetch(url, {
      method, credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("Cannot reach the server. Check that it is still running and try again.", 0);
  }
  let data = null;
  try { data = await response.json(); } catch { /* not JSON (for example a PDF) */ }
  if (!response.ok) {
    if (response.status === 403 && !retried) {                 // stale CSRF token: refresh once and retry
      const session = await fetch("/api/auth/session", { credentials: "same-origin" }).then((r) => r.json());
      setCsrf(session.csrf);
      return send(method, url, body, true);
    }
    if (response.status === 401 && !url.startsWith("/api/auth/login")) onUnauthorized();
    throw new ApiError(data?.error || `Request failed (${response.status}).`, response.status, data?.field);
  }
  if (data?.csrf) setCsrf(data.csrf);
  return data;
}

export const api = {
  get: (url) => send("GET", url),
  post: (url, body = {}) => send("POST", url, body),
  patch: (url, body = {}) => send("PATCH", url, body),
  del: (url) => send("DELETE", url),
};
