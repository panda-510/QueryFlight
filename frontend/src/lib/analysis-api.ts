export interface Finding {
  rule_id: string;
  title: string;
  severity: "high" | "medium" | "low" | "info";
  category: string;
  explanation: string;
  evidence: string;
  sql_fragment: string;
  location: { line: number; column: number; start: number; end: number } | null;
  recommendation: string;
  certainty: "structural" | "potential";
  verification_status: "not_runtime_verified";
}
export interface TableReference {
  name: string;
  alias: string | null;
  kind: string;
}
export interface QueryBlock {
  id: number;
  projections: string[];
  tables: TableReference[];
  columns: string[];
  joins: {
    kind: string;
    relation: string;
    condition: string | null;
    using: string[];
    column_relationships: string[];
  }[];
  where: string | null;
  filters: string[];
  aggregates: string[];
  windows: string[];
  group_by: string[];
  having: string | null;
  order_by: string[];
  limit: string | null;
  offset: string | null;
}
export interface Analysis {
  dialect: "postgres";
  engine_version: string;
  fingerprint_version: string;
  fingerprint: string;
  normalized_sql: string;
  findings: Finding[];
  verification_status: "not_runtime_verified";
  limitations: string[];
  structure: {
    query_type: string;
    tables: TableReference[];
    columns: string[];
    ctes: string[];
    subqueries: string[];
    blocks: QueryBlock[];
    ast: Record<string, unknown>;
  };
}
export async function analyzeSql(
  sql: string,
  signal: AbortSignal,
): Promise<Analysis> {
  const response = await fetch("/api/analysis/sql", {
    method: "POST",
    headers: { "X-QueryFlight": "1", "Content-Type": "application/json" },
    body: JSON.stringify({ sql }),
    signal: AbortSignal.any([signal, AbortSignal.timeout(10000)]),
  });
  if (!response.ok) {
    const error = (await response.json().catch(() => null)) as {
      message?: string;
    } | null;
    throw new Error(
      error?.message ||
        `Analysis failed (HTTP ${response.status}). Retry shortly.`,
    );
  }
  return response.json() as Promise<Analysis>;
}
