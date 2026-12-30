export interface SandboxSource {
  generation?: number;
  id: "managed_demo" | "external";
  name: string;
  schema: string | string[];
  ready: boolean;
  message?: string | null;
}

export interface SourceTable {
  name: string;
  relation_type: string;
  selectable: boolean;
  estimated_rows: number | null;
}

export interface CompatibilityReport {
  source: string;
  schema: string;
  selected_tables: string[];
  supported_tables: string[];
  unsupported: { table: string; object: string; reason: string; action: string }[];
  missing_dependencies: string[];
  constraints: number;
  indexes: number;
  schema_bytes: number;
  can_create: boolean;
  limitations: string[];
}

export interface SandboxStatus {
  available: boolean;
  state: "unavailable" | "not_created" | "creating" | "ready" | "failed" | "deleting" | "deleted";
  sandbox_id: string | null;
  source?: string;
  schema?: string;
  report?: CompatibilityReport;
  error?: string | null;
}

export interface SandboxColumn {
  name: string;
  data_type: string;
  nullable: boolean;
  identity: string;
}

export interface SandboxTable {
  schema: string;
  name: string;
  columns: SandboxColumn[];
  constraints: { name: string; kind: "p" | "u" | "f"; columns: string[]; ref_schema?: string | null; ref_table?: string | null; ref_columns: string[] }[];
  indexes: { name: string; columns: string[]; unique: boolean }[];
}

export interface SandboxDetail {
  sandbox_id: string;
  database: string;
  source: string;
  schema: string;
  tables: SandboxTable[];
  report: CompatibilityReport;
}

export async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    ...init,
    cache: "no-store",
    headers: { "X-QueryFlight": "1", "Content-Type": "application/json", ...init?.headers },
  });
  const result = (await response.json().catch(() => null)) as
    | (T & { message?: string })
    | null;
  if (!response.ok || result == null) {
    const area = url.startsWith("/api/setup/connections") || url === "/api/setup/resolve"
      ? "Database setup"
      : url.startsWith("/api/setup/targets") ? "API authorization"
      : url.startsWith("/api/setup/import") ? "Collection import"
      : url.startsWith("/api/benchmarks") ? "API benchmark"
      : url.startsWith("/api/experiments") ? "Index experiment"
      : url.startsWith("/api/simulations") ? "Scale simulation"
      : "Sandbox";
    const hint = response.status === 403 ? "Open QueryFlight on the local origin."
      : response.status === 422 ? "Check the required fields and limits."
      : "Check the local service and retry.";
    throw new Error(result?.message || `${area} failed (HTTP ${response.status}). ${hint}`);
  }
  return result as T;
}

export const getSandboxStatus = (signal?: AbortSignal) =>
  request<SandboxStatus>("/api/sandbox/status", { signal });

export const getSandboxSources = (signal?: AbortSignal) =>
  request<{ items: SandboxSource[] }>("/api/sandbox/sources", { signal });

export const getSourceTables = (source: string, schema: string, generation?: number, signal?: AbortSignal) =>
  request<{ items: SourceTable[]; truncated: boolean }>(
    `/api/sandbox/tables?source=${encodeURIComponent(source)}&schema=${encodeURIComponent(schema)}`,
    { signal, headers: source === "external" ? { "X-Profile-Generation": String(generation) } : {} },
  );

export const previewSandbox = (body: { source: string; schema: string; tables: string[] }) =>
  request<CompatibilityReport>("/api/sandbox/preview", {
    method: "POST",
    body: JSON.stringify(body),
  });

export const createSandbox = (body: { source: string; schema: string; tables: string[] }) =>
  request<SandboxStatus>("/api/sandbox", { method: "POST", body: JSON.stringify(body) });

export const inspectSandbox = (id: string, signal?: AbortSignal) =>
  request<SandboxDetail>(`/api/sandbox/${encodeURIComponent(id)}`, { signal });

export const deleteSandbox = (id: string) =>
  request<SandboxStatus>(`/api/sandbox/${encodeURIComponent(id)}`, { method: "DELETE" });
