import type {
  ApiErrorBody,
  AuditEntry,
  Job,
  JobListResponse,
  SchemaResponse,
} from "./types";

// In dev, Vite proxies "/api" → backend. In prod, set VITE_API_BASE_URL.
const BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

export class ApiError extends Error {
  code: string;
  status: number;
  requestId: string;

  constructor(status: number, body: ApiErrorBody | null, fallback: string) {
    super(body?.error?.message ?? fallback);
    this.status = status;
    this.code = body?.error?.code ?? "unknown";
    this.requestId = body?.error?.request_id ?? "-";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    // Send/store the httpOnly auth cookie even when the API is cross-origin
    // (prod with VITE_API_BASE_URL). Same-origin dev via the Vite proxy is
    // unaffected.
    credentials: "include",
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });

  if (!res.ok) {
    let body: ApiErrorBody | null = null;
    try {
      body = (await res.json()) as ApiErrorBody;
    } catch {
      body = null;
    }
    throw new ApiError(res.status, body, res.statusText);
  }

  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  getSchema: () => request<SchemaResponse>("/api/schema"),

  listJobs: (page: number, pageSize: number) =>
    request<JobListResponse>(`/api/jobs?page=${page}&page_size=${pageSize}`),

  searchJobs: (q: string, field: string, page: number, pageSize: number) =>
    request<JobListResponse>(
      `/api/jobs/search?q=${encodeURIComponent(q)}&field=${encodeURIComponent(
        field,
      )}&page=${page}&page_size=${pageSize}`,
    ),

  getJob: (jobId: string) =>
    request<Job>(`/api/jobs/${encodeURIComponent(jobId)}`),

  updateJob: (
    jobId: string,
    patch: Record<string, unknown>,
    expectedVersion: number,
  ) =>
    request<Job>(`/api/jobs/${encodeURIComponent(jobId)}`, {
      method: "PUT",
      body: JSON.stringify({ patch, expected_version: expectedVersion }),
    }),

  filterJobs: (filter: object, page: number, pageSize: number) =>
    request<JobListResponse>("/api/jobs/filter", {
      method: "POST",
      body: JSON.stringify({ filter, page, page_size: pageSize }),
    }),

  getAudit: (jobId: string) =>
    request<AuditEntry[]>(`/api/jobs/${encodeURIComponent(jobId)}/audit`),

  // --- Fallback auth ---------------------------------------------------------

  login: (username: string, password: string) =>
    request<{ actor: string }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),

  logout: () => request<{ ok: boolean }>("/api/auth/logout", { method: "POST" }),

  me: () => request<{ actor: string }>("/api/auth/me"),
};
