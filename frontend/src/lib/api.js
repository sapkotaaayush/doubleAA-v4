const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";
const TOKEN_KEY = "aa:token";

export function getToken() {
  try { return localStorage.getItem(TOKEN_KEY); } catch { return null; }
}
export function setToken(token) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch { /* private mode */ }
}
export function clearToken() { setToken(null); }

function authHeader() {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function parseError(res) {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail) && body.detail[0]?.msg) return body.detail[0].msg;
  } catch { /* not JSON */ }
  return `Request failed (${res.status})`;
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: { ...(options.headers || {}), ...authHeader() },
  });
  if (!res.ok) throw new ApiError(await parseError(res), res.status);
  if (res.status === 204) return null;
  return res.json();
}

// ── Auth ──────────────────────────────────────────────────────────────────
export async function signup({ email, password, display_name }) {
  return request("/auth/signup", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password, display_name }),
  });
}
export async function login({ email, password }) {
  return request("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
}
export async function fetchMe() { return request("/auth/me"); }

// ── Core flow ─────────────────────────────────────────────────────────────
export async function extractQuestions(file) {
  const formData = new FormData();
  formData.append("file", file);
  return request("/extract-questions", { method: "POST", body: formData });
}

/**
 * submissions shape (v4):
 * [
 *   {
 *     question_id: "q1",
 *     question_text: "...",
 *     sub_answers: [
 *       {
 *         sub_question_id: "q1_s1",
 *         sub_question_text: "...",
 *         intent: "define",
 *         student_answer: "...",
 *         model_answer: null | string,           // user-typed override
 *         model_answer_from_pdf: null | string,  // from extraction response
 *       },
 *       ...
 *     ]
 *   },
 *   ...
 * ]
 */
export async function analyzeAnswers({ submissions, pdf_filename, title }) {
  return request("/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ submissions, pdf_filename, title }),
  });
}

// ── History ───────────────────────────────────────────────────────────────
export async function listHistory({ limit = 20, offset = 0 } = {}) {
  return request(`/history?limit=${limit}&offset=${offset}`);
}
export async function getHistoryEntry(id) { return request(`/history/${id}`); }
export async function deleteHistoryEntry(id) {
  return request(`/history/${id}`, { method: "DELETE" });
}
