import { clearSession, getToken } from "./auth";

export type Attribute = {
  id: string;
  key: string;
  label: string;
  value: string | null;
  status: "found" | "missing" | "ambiguous" | string;
  source_fragment: string | null;
  source_locator: string | null;
  normalized_date?: string | null;
};

export type Version = {
  id: string;
  document_id: string;
  version_number: number;
  status: string;
  status_message?: string | null;
  created_at: string;
  edit_request?: string | null;
  parent_version_id?: string | null;
  attributes: Attribute[];
};

export type DocumentSummary = {
  id: string;
  title: string;
  original_filename: string;
  format: string;
  created_at: string;
  updated_at: string;
  latest_version: number | null;
  latest_status: string | null;
};

export type DocumentDetail = {
  id: string;
  title: string;
  original_filename: string;
  format: string;
  created_at: string;
  updated_at: string;
  versions: Version[];
};

export type Citation = {
  chunk_id: string;
  locator: string;
  snippet: string;
  score?: number | null;
};

export type ChatMessage = {
  id: string;
  role: string;
  content: string;
  citations: Citation[];
  created_at: string;
};

export type DiffHunk = { op: "equal" | "insert" | "delete" | string; text: string };

export type EditProposal = {
  id: string;
  document_id: string;
  base_version_id: string;
  request_text: string;
  proposed_text: string;
  diff: DiffHunk[];
  status: string;
  created_at: string;
};

export type CompareResult = {
  version_a: Version;
  version_b: Version;
  text_diff: DiffHunk[];
  attribute_diffs: Array<{
    key: string;
    label: string;
    old_value: string | null;
    new_value: string | null;
    old_status?: string | null;
    new_status?: string | null;
    old_source_locator?: string | null;
    new_source_locator?: string | null;
    old_normalized_date?: string | null;
    new_normalized_date?: string | null;
    changed: boolean;
  }>;
};

export type Me = {
  id: string;
  username: string;
  name: string;
  is_admin: boolean;
};

const API = "/api";

function authHeaders(extra?: HeadersInit): HeadersInit {
  const token = getToken();
  return {
    ...(extra || {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}

function formatDetail(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object" && "hint" in detail) {
    return String((detail as { hint?: string }).hint || "Ошибка запроса");
  }
  if (detail && typeof detail === "object" && "error" in detail) {
    return String((detail as { error?: string }).error);
  }
  try {
    return JSON.stringify(detail);
  } catch {
    return "Ошибка запроса";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(authHeaders(init?.headers));
  const res = await fetch(`${API}${path}`, { ...init, headers });
  if (res.status === 401 && !path.startsWith("/auth/login") && !path.startsWith("/auth/register")) {
    clearSession();
    if (!window.location.pathname.startsWith("/login")) {
      window.location.href = "/login";
    }
  }
  if (!res.ok) {
    let detail: unknown = res.statusText;
    try {
      const data = await res.json();
      detail = data.detail ?? data;
    } catch {
      /* ignore */
    }
    throw new Error(formatDetail(detail));
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export const api = {
  health: () =>
    request<{
      status: string;
      llm_mode: string;
      auth?: string;
      llm_fallback?: boolean;
      database?: string;
      parser?: string;
    }>("/health"),
  login: (username: string, password: string) =>
    request<{ access_token: string; user: Me }>("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    }),
  register: (username: string, password: string, display_name: string) =>
    request<{ access_token: string; user: Me }>("/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password, display_name }),
    }),
  me: () => request<Me>("/me"),
  listDocuments: () => request<DocumentSummary[]>("/documents"),
  getDocument: (id: string) => request<DocumentDetail>(`/documents/${id}`),
  upload: async (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return request<DocumentDetail>("/documents", { method: "POST", body: fd });
  },
  deleteDocument: (id: string) => request<void>(`/documents/${id}`, { method: "DELETE" }),
  versionText: (docId: string, versionId: string) =>
    request<{ plain_text: string; status: string; status_message?: string }>(
      `/documents/${docId}/versions/${versionId}/text`,
    ),
  downloadUrl: (docId: string, versionId: string) => {
    const token = getToken();
    const q = token ? `?access_token=${encodeURIComponent(token)}` : "";
    // Prefer Authorization via fetch; for <a href> we keep path and open via fetch blob in UI if needed
    return `${API}/documents/${docId}/versions/${versionId}/download${q}`;
  },
  chatHistory: (docId: string, versionId?: string) =>
    request<ChatMessage[]>(
      `/documents/${docId}/chat${versionId ? `?version_id=${versionId}` : ""}`,
    ),
  ask: (docId: string, versionId: string, question: string) =>
    request<{ answer: string; citations: Citation[]; insufficient: boolean }>(
      `/documents/${docId}/chat`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ version_id: versionId, question }),
      },
    ),
  proposeEdit: (docId: string, versionId: string, request_text: string) =>
    request<EditProposal>(`/documents/${docId}/edits`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ version_id: versionId, request_text }),
    }),
  confirmEdit: (docId: string, proposalId: string, accept: boolean) =>
    request<Version | EditProposal>(`/documents/${docId}/edits/${proposalId}/confirm`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ accept }),
    }),
  attributes: (docId: string, versionId: string) =>
    request<Attribute[]>(`/documents/${docId}/versions/${versionId}/attributes`),
  compare: (docId: string, version_a_id: string, version_b_id: string) =>
    request<CompareResult>(`/documents/${docId}/compare`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ version_a_id, version_b_id }),
    }),
};
