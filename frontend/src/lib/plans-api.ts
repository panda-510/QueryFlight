export interface PlanNode {
  node_id: string;
  node_type: string;
  parent_relationship: string | null;
  relation: string | null;
  schema_name: string | null;
  alias: string | null;
  index_name: string | null;
  join_type: string | null;
  strategy: string | null;
  startup_cost: number | null;
  total_cost: number | null;
  estimated_rows: number | null;
  estimated_width: number | null;
  parallel_aware: boolean | null;
  workers_planned: number | null;
  conditions: Record<string, string>;
  sort_keys: string[];
  group_keys: string[];
  children: PlanNode[];
}
export interface PlanFinding {
  finding_id: string;
  rule_id: string;
  rule_version: string;
  node_ids: string[];
  category: string;
  title: string;
  description: string;
  severity: "info" | "low" | "medium";
  confidence: "low" | "medium" | "high";
  estimated_metrics: Record<string, number>;
  evidence: string[];
  missing_evidence: string[];
  recommendation: string;
}
export interface PlanResponse {
  plan_type: "estimated";
  database: "managed_demo" | "external";
  profile_name: string | null;
  postgres_version: string;
  rule_version: string;
  node_count: number;
  root_startup_cost: number | null;
  root_total_cost: number | null;
  root_estimated_rows: number | null;
  root: PlanNode;
  findings: PlanFinding[];
  omitted_findings: number;
  warnings: string[];
  limits: {
    sql_bytes: number;
    statement_ms: number;
    lock_ms: number;
    concurrency: number;
    response_bytes: number;
    max_nodes: number;
    max_depth: number;
    max_findings: number;
  };
}
export async function requestPlan(
  sql: string,
  signal: AbortSignal,
  database: "managed_demo" | "external" = "managed_demo",
  generation?: number,
): Promise<PlanResponse> {
  const response = await fetch("/api/plans/explain", {
    method: "POST",
    headers: {
      "X-QueryFlight": "1", "Content-Type": "application/json",
      ...(database === "external" ? { "X-Profile-Generation": String(generation) } : {}),
    },
    body: JSON.stringify({ sql, database }),
    signal: AbortSignal.any([signal, AbortSignal.timeout(10000)]),
  });
  const data = await response.json();
  if (!response.ok)
    throw new Error(
      typeof data.message === "string"
        ? data.message
        : "Estimated plan could not be retrieved.",
      { cause: response.status },
    );
  return data as PlanResponse;
}
