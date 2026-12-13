import { get } from "./api";

export interface TraceSummary {
  trace_id: string;
  method: string;
  route: string;
  started_at: string;
  status_code: number | null;
  duration_ms: number;
  outcome: "completed" | "failed";
  query_count: number;
  sql_duration_ms: number;
  dropped_queries: number;
}
export interface SQLTrace {
  trace_id: string;
  order: number;
  duration_ms: number;
  success: boolean;
  statement: string | null;
  fingerprint: string | null;
  fingerprint_version: string | null;
  source: { file: string; line: number; function: string } | null;
}
export interface TraceDetail extends TraceSummary {
  queries: SQLTrace[];
  analysis?: RuntimeAnalysis;
}
export interface TracePage {
  items: TraceSummary[];
  total: number;
  retained_count: number;
  successful_count: number;
  failed_count: number;
  capacity: number;
  max_page_size: number;
  limit: number;
  offset: number;
}
export const getTraces = (params: URLSearchParams, signal: AbortSignal) =>
  get<TracePage>(`/api/traces?${params}`, signal);
export async function getTrace(id: string, signal: AbortSignal) {
  try {
    return await get<TraceDetail>(
      `/api/traces/${encodeURIComponent(id)}`,
      signal,
    );
  } catch (error) {
    if (error instanceof Error && error.message.includes("HTTP 404"))
      throw new Error(
        "This trace is no longer retained. It may have been evicted or the server restarted. Refresh the list or generate another demo request.",
        { cause: error },
      );
    throw error;
  }
}

export interface DetectionConfig {
  repeat_min: number;
  nplus_min: number;
  slow_ms: number;
  cumulative_ms: number;
  max_findings: number;
}
export interface QueryGroup {
  group_id: string;
  fingerprint: string | null;
  fingerprint_version: string | null;
  representative_order: number | null;
  execution_count: number;
  successful_count: number;
  failed_count: number;
  cumulative_ms: number;
  minimum_ms: number;
  maximum_ms: number;
  mean_ms: number;
  sql_duration_share: number | null;
  first_order: number;
  last_order: number;
  event_orders: number[];
  sources: NonNullable<SQLTrace["source"]>[];
  suppression_reason: string | null;
}
export interface RuntimeFinding {
  finding_id: string;
  rule_id: string;
  rule_version: string;
  category:
    | "potential_nplus1"
    | "repeated_query"
    | "slow_execution"
    | "high_cumulative_cost";
  title: string;
  description: string;
  severity: "low" | "medium" | "high";
  confidence: "low" | "medium" | "high";
  trace_id: string;
  group_id: string;
  fingerprint: string | null;
  fingerprint_version: string | null;
  event_orders: number[];
  signals: string[];
  observed: Record<string, number>;
  thresholds: Record<string, number>;
  evidence: string[];
  limitations: string[];
  recommendation: string;
}
export interface RuntimeAnalysis {
  engine_version: string;
  trace_id: string;
  status: "complete" | "partial" | "unavailable";
  thresholds: DetectionConfig;
  groups: QueryGroup[];
  findings: RuntimeFinding[];
  finding_count: number;
  omitted_findings: number;
  analyzed_events: number;
  ungrouped_events: number;
  incomplete_reasons: string[];
}
