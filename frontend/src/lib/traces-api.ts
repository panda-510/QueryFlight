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
