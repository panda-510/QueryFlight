export interface ProfileStatus {
  configured: boolean;
  connected: boolean;
  profile: string | null;
  environment: "development" | "test" | null;
  database: string | null;
  schemas: string[];
  postgres_version: string | null;
  generation: number;
  read_only: boolean;
  plan_available: boolean;
}

export interface SchemaItem {
  name: string;
  table_count: number;
}

export interface TableItem {
  schema: string;
  name: string;
  relation_type: "table" | "partitioned table" | "view" | "materialized view";
  estimated_rows: number | null;
  column_count: number;
}

export interface TableDetails extends TableItem {
  size_bytes: number;
  metadata_limited: boolean;
  columns: {
    name: string;
    data_type: string;
    nullable: boolean;
    has_default: boolean;
    primary_key: boolean;
    foreign_key: boolean;
  }[];
  constraints: {
    name: string;
    kind: "primary key" | "foreign key" | "unique";
    columns: string[];
    referenced_schema: string | null;
    referenced_table: string | null;
    referenced_columns: string[];
  }[];
  indexes: {
    name: string;
    access_method: string;
    columns: string[];
    unique: boolean;
    primary: boolean;
    valid: boolean;
    partial: boolean;
  }[];
}

export interface SchemaObservation {
  code: string;
  title: string;
  detail: string;
  confidence: "low" | "medium";
  evidence: string[];
}

export interface SchemaAnalysis {
  profile: string;
  database: string;
  generation: number;
  analysis: {
    fingerprint: string;
    findings: { rule_id: string; title: string; explanation: string }[];
  };
  observations: SchemaObservation[];
  limitations: string[];
}

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
    cache: "no-store",
  });
  const data = (await response.json().catch(() => null)) as
    | (T & { message?: string })
    | null;
  if (!response.ok)
    throw new Error(data?.message || `Database request failed (HTTP ${response.status}).`, { cause: response.status });
  return data as T;
}

export const getDatabaseStatus = (signal?: AbortSignal) =>
  api<ProfileStatus>("/api/database/status", { signal });

const activeHeaders = (generation?: number) => ({"X-QueryFlight":"1","X-Profile-Generation":String(generation)});
export const verifyDatabase = (generation?:number) =>
  api<{ verified: boolean; profile: string; postgres_version: string }>(
    "/api/database/connection/verify",
    { method: "POST", body: "{}", headers:activeHeaders(generation) },
  );

export const connectDatabase = (profile: string,generation?:number) =>
  api<ProfileStatus>("/api/database/connection", {
    method: "POST",
    body: JSON.stringify({ profile }),headers:activeHeaders(generation),
  });

export const disconnectDatabase = (generation?:number) =>
  api<ProfileStatus>("/api/database/connection", { method: "DELETE",headers:activeHeaders(generation) });

export const getSchemas = (generation: number, signal?: AbortSignal) =>
  api<{ items: SchemaItem[]; generation: number }>("/api/database/schemas", { signal, headers: activeHeaders(generation) });

export const getTables = (
  schema: string,
  generation: number,
  offset = 0,
  signal?: AbortSignal,
) =>
  api<{
    items: TableItem[];
    total: number;
    limit: number;
    offset: number;
    has_more: boolean;
    truncated: boolean;
    generation: number;
  }>(
    `/api/database/tables?schema=${encodeURIComponent(schema)}&limit=25&offset=${offset}`,
    { signal, headers: activeHeaders(generation) },
  );

export const getTableDetails = (schema: string, table: string, generation: number, signal?: AbortSignal) =>
  api<{ table: TableDetails; generation: number }>(
    `/api/database/tables/${encodeURIComponent(schema)}/${encodeURIComponent(table)}`,
    { signal, headers: activeHeaders(generation) },
  );

export const analyzeWithSchema = (sql: string, generation: number, signal: AbortSignal) =>
  api<SchemaAnalysis>("/api/database/analyze", {
    method: "POST",
    headers: activeHeaders(generation),
    body: JSON.stringify({ sql }),
    signal: AbortSignal.any([signal, AbortSignal.timeout(12000)]),
  });
