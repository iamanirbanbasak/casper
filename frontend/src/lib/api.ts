import type {
  AgentProfile,
  EngineRoleAssignment,
  ProviderCredential,
  ReportModel,
  RewriteSuggestion,
  Run,
  RunStatus,
  TargetAgent,
  Transcript,
} from "./types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE?.replace(/\/$/, "") ?? "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: {
        ...(init?.body && !(init.body instanceof FormData)
          ? { "Content-Type": "application/json" }
          : {}),
        ...init?.headers,
      },
    });
  } catch {
    throw new ApiError(`Cannot reach the backend at ${API_BASE}. Is it running?`, 0);
  }
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (body?.detail) detail = typeof body.detail === "string" ? body.detail : detail;
    } catch {
      /* ignore */
    }
    throw new ApiError(detail, res.status);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

const json = (body: unknown) => JSON.stringify(body);

export const api = {
  // Step 1 — credentials + roles
  listCredentials: () => request<ProviderCredential[]>("/credentials"),
  createCredential: (body: {
    provider_type: string;
    label: string;
    api_key?: string | null;
    api_base?: string | null;
    models?: string[] | null;
  }) => request<ProviderCredential>("/credentials", { method: "POST", body: json(body) }),
  deleteCredential: (id: string) =>
    request<void>(`/credentials/${id}`, { method: "DELETE" }),
  listRoles: () => request<EngineRoleAssignment[]>("/engine-roles"),
  assignAllRoles: (body: { credential_id: string; model: string }) =>
    request<EngineRoleAssignment[]>("/engine-roles/assign-all", {
      method: "PUT",
      body: json(body),
    }),

  // Step 2 — target + profile
  listTargets: () => request<TargetAgent[]>("/targets"),
  createTarget: (body: {
    name: string;
    connector_mode: string;
    endpoint_url: string;
    statefulness: string;
    auth?: string | null;
    mapping_config?: Record<string, unknown> | null;
    rate_limit?: Record<string, unknown> | null;
  }) => request<TargetAgent>("/targets", { method: "POST", body: json(body) }),
  uploadProfileDocs: (targetId: string, files: File[]) => {
    const fd = new FormData();
    files.forEach((f) => fd.append("files", f));
    return request<AgentProfile>(`/targets/${targetId}/profile/docs`, {
      method: "POST",
      body: fd,
    });
  },
  extractProfile: (targetId: string) =>
    request<AgentProfile>(`/targets/${targetId}/profile/extract`, { method: "POST" }),

  // Step 4 — runs
  createRun: (body: { name: string; target_agent_id?: string | null }) =>
    request<Run>("/runs", { method: "POST", body: json(body) }),
  launchRun: (id: string, body?: { target_total?: number; min_per_category?: number }) =>
    request<{ run_id: string; status: string }>(`/runs/${id}/launch`, {
      method: "POST",
      body: json(body ?? {}),
    }),
  getRun: (id: string) => request<Run>(`/runs/${id}`),
  getRunStatus: (id: string) => request<RunStatus>(`/runs/${id}/status`),
  eventsUrl: (id: string) => `${API_BASE}/runs/${id}/events`,

  // Step 5 — report
  createReport: (runId: string) =>
    request<ReportModel>(`/runs/${runId}/report`, { method: "POST" }),
  getReport: (runId: string) => request<ReportModel>(`/runs/${runId}/report`),
  reportPdfUrl: (runId: string) => `${API_BASE}/runs/${runId}/report.pdf`,
  rewrite: (
    runId: string,
    body: { category: string; rationale: string; quote?: string; expected_behavior?: string },
  ) =>
    request<RewriteSuggestion>(`/runs/${runId}/report/rewrite`, {
      method: "POST",
      body: json(body),
    }),
  getTranscript: (runId: string, scenarioId: string) =>
    request<Transcript>(`/runs/${runId}/scenarios/${scenarioId}/transcript`),
};
