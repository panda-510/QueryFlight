import { drafts, readSetting, saveSetting } from "@/lib/workspace";
import { Theme } from "@/lib/theme";
import { useContext, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import CodeMirror, { EditorView } from "@uiw/react-codemirror";
import { PostgreSQL, sql } from "@codemirror/lang-sql";
import { Activity, Copy, Play, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/empty-state";
import { errorMessage } from "@/lib/api";
import {
  getTrace,
  getTraces,
  type SQLTrace,
  type TraceDetail,
  type TracePage,
} from "@/lib/traces-api";
import { RuntimeFindings } from "@/components/runtime-findings";
import { RuntimeComparison } from "@/components/runtime-comparison";
import { cn } from "@/lib/utils";

const sqlExtensions = [
  EditorView.cspNonce.of(document.querySelector<HTMLMetaElement>('meta[name="editor-style"]')?.content ?? ""),
  sql({ dialect: PostgreSQL }),
  EditorView.lineWrapping,
  EditorView.contentAttributes.of({
    "aria-label": "Sanitized SQL (read-only)",
  }),
];
const ms = (value: number) => `${value.toFixed(3)} ms`;
const inputClass = "mt-1 w-full rounded-md border bg-card px-3 py-2 text-sm";

function QueryRow({ query, maximum }: { query: SQLTrace; maximum: number }) {
  const theme = useContext(Theme);
  const [open, setOpen] = useState(false);
  const [copyStatus, setCopyStatus] = useState("");
  const navigate = useNavigate();
  async function copy() {
    try {
      await navigator.clipboard.writeText(query.statement!);
      setCopyStatus("Sanitized SQL copied.");
    } catch {
      setCopyStatus(
        "Clipboard unavailable. Select the SQL text and copy it manually.",
      );
    }
  }
  return (
    <details
      id={`sql-event-${query.order}`}
      data-query
      className="min-w-0 border-b last:border-b-0"
      onToggle={(event) => setOpen(event.currentTarget.open)}
    >
      <summary className="cursor-pointer p-4 text-sm focus-visible:outline-primary">
        <span className="font-mono">Query {query.order}</span>
        <span
          className={cn(
            "ml-3",
            query.success ? "text-success" : "text-destructive",
          )}
        >
          {query.success ? "Succeeded" : "Failed"}
        </span>
        <span className="ml-3 font-mono">{ms(query.duration_ms)}</span>
        <span className="mt-2 block h-2 rounded bg-muted" aria-hidden="true">
          <span
            className="block h-2 rounded bg-primary"
            style={{
              width: `${maximum > 0 ? (query.duration_ms / maximum) * 100 : 0}%`,
            }}
          />
        </span>
        <span className="mt-2 block break-all font-mono text-xs text-muted-foreground">
          {query.statement
            ? query.statement.slice(0, 120) +
              (query.statement.length > 120 ? "…" : "")
            : "SQL unavailable: sanitization or capture limit"}
        </span>
      </summary>
      {open && (
        <div className="min-w-0 space-y-4 px-4 pb-5">
          {query.statement ? (
            <>
              <div
                className="overflow-hidden rounded-md border"
                aria-label={`Sanitized SQL for query ${query.order}`}
              >
                <CodeMirror
                  theme={theme}
                  value={query.statement}
                  extensions={sqlExtensions}
                  editable={false}
                  readOnly
                  maxHeight="256px"
                  basicSetup={{
                    lineNumbers: true,
                    foldGutter: false,
                    highlightActiveLine: false,
                  }}
                />
              </div>
              <div className="flex flex-wrap gap-2">
                <Button variant="outline" size="sm" onClick={copy}>
                  <Copy size={14} aria-hidden="true" />
                  Copy sanitized SQL
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    navigate("/analyzer", {
                      state: { runtimeSql: query.statement },
                    })
                  }
                >
                  Open in SQL Analyzer
                </Button>
              </div>
              <p className="text-xs text-muted-foreground">
                Static analysis parses this sanitized representation only.
                Placeholders may not be supported; original values are never
                restored.
              </p>
            </>
          ) : (
            <p className="text-sm">
              No safe statement was captured. Raw SQL is never used as a
              fallback.
            </p>
          )}
          <p role="status" className="text-xs">
            {copyStatus}
          </p>
          <dl className="space-y-2 break-all text-xs">
            <div>
              <dt className="font-semibold">Fingerprint</dt>
              <dd className="font-mono">
                {query.fingerprint ?? "Unavailable"}
              </dd>
            </div>
            <div>
              <dt className="font-semibold">Fingerprint version</dt>
              <dd className="font-mono">
                {query.fingerprint_version ?? "Unavailable"}
              </dd>
            </div>
            <div>
              <dt className="font-semibold">Source</dt>
              <dd>
                {query.source
                  ? `${query.source.file}:${query.source.line} · ${query.source.function}`
                  : "Not captured (source inspection is opt-in)."}
              </dd>
            </div>
          </dl>
        </div>
      )}
    </details>
  );
}

function Detail({ trace }: { trace: TraceDetail }) {
  const maximum = Math.max(0, ...trace.queries.map((q) => q.duration_ms));
  return (
    <section
      className="mt-8 min-w-0 rounded-lg border bg-card"
      aria-labelledby="request-detail"
    >
      <div className="border-b p-5">
        <h2 id="request-detail" className="text-lg font-semibold">
          Request details
        </h2>
        <p className="mt-2 break-all font-mono text-sm">
          {trace.method} {trace.route}
        </p>
        <p className="mt-2 break-all font-mono text-xs text-muted-foreground">
          {trace.trace_id}
        </p>
        <dl className="mt-5 grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
          <div>
            <dt className="text-muted-foreground">HTTP duration</dt>
            <dd className="mt-1 font-mono">{ms(trace.duration_ms)}</dd>
          </div>
          <div>
            <dt className="text-muted-foreground">Recorded SQL</dt>
            <dd className="mt-1">{trace.query_count} queries</dd>
          </div>
          <div>
            <dt className="text-muted-foreground">Cumulative SQL</dt>
            <dd className="mt-1 font-mono">{ms(trace.sql_duration_ms)}</dd>
          </div>
          <div>
            <dt className="text-muted-foreground">Completion</dt>
            <dd className="mt-1">
              {trace.outcome} · HTTP {trace.status_code ?? "unobserved"}
            </dd>
          </div>
        </dl>
        {trace.dropped_queries > 0 && (
          <p className="mt-4 text-sm text-warning">
            Truncated capture: {trace.dropped_queries} SQL events dropped.
            Counts and SQL totals include recorded events only.
          </p>
        )}
        <p className="mt-4 text-xs leading-5 text-muted-foreground">
          Ordered query durations, not a waterfall. Bars compare individual
          cursor durations. Their sum may overlap and is not exclusive database
          wall-clock time. Cursor timing excludes connection acquisition, result
          fetching and ORM processing.
        </p>
      </div>
      <RuntimeFindings analysis={trace.analysis} queries={trace.queries} />
      <h3 className="border-b px-5 py-3 font-semibold">
        Ordered SQL executions
      </h3>
      {trace.queries.length ? (
        trace.queries.map((q) => (
          <QueryRow key={q.order} query={q} maximum={maximum} />
        ))
      ) : (
        <p className="p-5 text-sm">
          No SQL events were recorded for this request.
        </p>
      )}
    </section>
  );
}

export function Explorer() {
  const [params, setParams] = useSearchParams();
  const selected = params.get("trace");
  const [query, setQuery] = useState(() => ({
    endpoint: drafts.traces.endpoint,
    method: readSetting("method", /^(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS|CONNECT|TRACE|OTHER)$/, drafts.traces.method),
    status: readSetting("status", /^(unknown|[1-5][0-9]{2})$/, drafts.traces.status),
    offset: drafts.traces.endpoint ? drafts.traces.offset : Number(readSetting("offset", /^\d{1,6}$/, "0")),
  }));
  const [endpoint, setEndpoint] = useState(query.endpoint);
  const [method, setMethod] = useState(query.method);
  const [status, setStatus] = useState(query.status);
  useEffect(() => {
    drafts.traces = query;
    saveSetting("method", query.method);
    saveSetting("status", query.status);
    saveSetting("offset", query.endpoint ? "" : String(query.offset));
  }, [query]);
  const [revision, setRevision] = useState(0);
  const pageKey = JSON.stringify([query, revision]);
  const detailKey = `${selected}/${revision}`;
  const [pageResult, setPageResult] = useState<{
    key: string;
    data?: TracePage;
    error?: string;
  } | null>(null);
  const [detailResult, setDetailResult] = useState<{
    key: string;
    data?: TraceDetail;
    error?: string;
  } | null>(null);
  const loading = pageResult?.key !== pageKey;
  const page = !loading ? pageResult?.data : null;
  const error = !loading ? pageResult?.error : "";
  const detailLoading = Boolean(selected) && detailResult?.key !== detailKey;
  const detail = selected && !detailLoading ? detailResult?.data : null;
  const detailError = selected && !detailLoading ? detailResult?.error : "";
  const [demoStatus, setDemoStatus] = useState("");
  const [demoError, setDemoError] = useState("");
  const [demoRunning, setRunning] = useState(false);
  const [comparisonRunning, setComparisonRunning] = useState(false);
  const running = demoRunning || comparisonRunning;
  const demoController = useRef<AbortController | null>(null);
  useEffect(() => () => demoController.current?.abort(), []);
  useEffect(() => {
    const controller = new AbortController();
    const search = new URLSearchParams({ offset: String(query.offset) });
    if (query.endpoint) search.set("endpoint", query.endpoint);
    if (query.method) search.set("method", query.method);
    if (query.status) search.set("status", query.status);
    getTraces(search, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setPageResult({ key: pageKey, data });
      })
      .catch((cause) => {
        if (!controller.signal.aborted)
          setPageResult({ key: pageKey, error: errorMessage(cause) });
      });
    return () => controller.abort();
  }, [query, pageKey]);
  useEffect(() => {
    if (!selected) return;
    const controller = new AbortController();
    getTrace(selected, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted)
          setDetailResult({ key: detailKey, data });
      })
      .catch((cause) => {
        if (!controller.signal.aborted)
          setDetailResult({ key: detailKey, error: errorMessage(cause) });
      });
    return () => controller.abort();
  }, [selected, detailKey]);
  async function generate() {
    if (demoController.current) return;
    const controller = new AbortController();
    demoController.current = controller;
    setRunning(true);
    setDemoError("");
    const operations = [
      ["healthy", 200],
      ["multiple", 200],
      ["failure", 503],
    ] as const;
    try {
      for (const [index, [name, expected]] of operations.entries()) {
        setDemoStatus(`Generating request ${index + 1} of 3…`);
        const response = await fetch(`/api/runtime-demo/${name}`, {
          signal: AbortSignal.any([
            controller.signal,
            AbortSignal.timeout(15000),
          ]),
        });
        await response.arrayBuffer();
        if (response.status !== expected)
          throw new Error(
            `Demo request ${index + 1} returned HTTP ${response.status}; expected ${expected}. Check the local database and retry.`,
          );
      }
      setDemoStatus(
        "3 real requests captured, including one intentional HTTP 503 / SQL failure.",
      );
    } catch (cause) {
      if (!controller.signal.aborted) {
        setDemoStatus("");
        setDemoError(errorMessage(cause));
      }
    } finally {
      demoController.current = null;
      if (!controller.signal.aborted) {
        setRunning(false);
        setEndpoint("");
        setMethod("");
        setStatus("");
        setQuery({ endpoint: "", method: "", status: "", offset: 0 });
        setRevision((n) => n + 1);
      }
    }
  }
  return (
    <>
      <p className="mb-3 text-xs font-semibold uppercase tracking-widest text-muted-foreground">
        Full instrumentation · Local demo
      </p>
      <h1 className="text-3xl font-semibold tracking-tight">
        Request Explorer
      </h1>
      <p className="mt-3 max-w-3xl text-sm leading-6 text-muted-foreground">
        Generate real HTTP requests, select one below, then inspect the SQL it
        executed. Only the local runtime demo is captured; dashboard and
        Explorer requests are excluded.
      </p>
      <div className="mt-6 flex flex-wrap gap-3">
        <Button onClick={generate} disabled={running}>
          <Play size={16} aria-hidden="true" />
          {demoRunning ? "Generating demo requests…" : "Generate demo traffic"}
        </Button>
        <Button
          variant="outline"
          disabled={loading || running}
          onClick={() => {
            setQuery((q) => ({ ...q, offset: 0 }));
            setRevision((n) => n + 1);
          }}
        >
          <RefreshCw size={16} aria-hidden="true" />
          Refresh traces
        </Button>
        <Link to="/" className="self-center text-sm text-link underline">
          Back to overview
        </Link>
      </div>
      <p className="mt-3 text-sm" role="status">
        {demoStatus}
      </p>
      {demoError && (
        <p className="mt-3 text-sm text-destructive" role="alert">
          {demoError}
        </p>
      )}
      <RuntimeComparison
        disabled={running}
        onBusy={setComparisonRunning}
        onSelect={(id) => {
          setParams({ trace: id });
          setQuery({ endpoint: "", method: "", status: "", offset: 0 });
          setEndpoint("");
          setMethod("");
          setStatus("");
          setRevision((n) => n + 1);
        }}
      />
      <form
        className="mt-6 grid gap-3 sm:grid-cols-[2fr_1fr_1fr_auto]"
        onSubmit={(event) => {
          event.preventDefault();
          setParams({});
          setQuery({ endpoint, method, status, offset: 0 });
        }}
      >
        <label className="text-xs font-medium">
          Endpoint search
          <input
            className={inputClass}
            value={endpoint}
            maxLength={256}
            onChange={(e) => setEndpoint(e.target.value)}
            placeholder="Normalized route, e.g. /multiple"
          />
        </label>
        <label className="text-xs font-medium">
          HTTP method
          <select
            className={inputClass}
            value={method}
            onChange={(e) => setMethod(e.target.value)}
          >
            <option value="">All methods</option>
            {[
              "GET",
              "POST",
              "PUT",
              "PATCH",
              "DELETE",
              "HEAD",
              "OPTIONS",
              "CONNECT",
              "TRACE",
              "OTHER",
            ].map((m) => (
              <option key={m}>{m}</option>
            ))}
          </select>
        </label>
        <label className="text-xs font-medium">
          Response status
          <input
            className={inputClass}
            value={status}
            onChange={(e) => setStatus(e.target.value)}
            placeholder="200, 503 or unknown"
            pattern="(unknown|[1-5][0-9]{2})"
            maxLength={7}
          />
        </label>
        <Button
          variant="outline"
          type="submit"
          className="self-end"
          disabled={running}
        >
          Apply filters
        </Button>
      </form>
      {loading && (
        <p role="status" className="mt-6 text-sm">
          Loading captured traces…
        </p>
      )}
      {error && (
        <div className="mt-6 rounded-md border p-4">
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
          <Button
            variant="outline"
            className="mt-3"
            onClick={() => setRevision((n) => n + 1)}
          >
            Retry traces
          </Button>
        </div>
      )}
      {page && (
        <>
          <p className="mt-5 text-sm" data-testid="retained-summary">
            {page.retained_count} retained · {page.successful_count} successful
            · {page.failed_count} failed
          </p>
          <p className="mt-2 text-xs leading-5 text-muted-foreground">
            Up to {page.capacity} completed requests in this server process;
            cleared on restart, oldest evicted at capacity. These are retained
            statistics, not lifetime totals. Successful means completed HTTP
            2xx/3xx; all others count as failed. No automatic polling.
          </p>
          {page.items.length ? (
            <div
              className="mt-4 overflow-x-auto rounded-lg border bg-card"
              tabIndex={0}
              role="region"
              aria-label="Captured requests; scroll horizontally for all columns"
            >
              <table className="w-full min-w-[680px] text-left text-sm">
                <caption className="sr-only">
                  Captured requests, newest start time first
                </caption>
                <thead className="border-b bg-muted text-xs text-muted-foreground">
                  <tr>
                    {[
                      "Request",
                      "Status",
                      "HTTP duration",
                      "SQL",
                      "Started",
                    ].map((h) => (
                      <th className="px-4 py-3" key={h} scope="col">
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {page.items.map((t) => (
                    <tr
                      key={t.trace_id}
                      className={cn(
                        "border-b last:border-0",
                        selected === t.trace_id && "bg-accent",
                      )}
                    >
                      <td className="px-4 py-3">
                        <button
                          aria-pressed={selected === t.trace_id}
                          className="text-left font-mono text-xs text-link underline"
                          onClick={() => setParams({ trace: t.trace_id })}
                        >
                          {t.method}{" "}
                          <span className="break-all">{t.route}</span>
                        </button>
                      </td>
                      <td className="px-4 py-3">
                        {t.status_code ?? "Unobserved"}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">
                        {ms(t.duration_ms)}
                      </td>
                      <td className="px-4 py-3">
                        {t.query_count}
                        {t.dropped_queries > 0 ? "+ dropped" : ""}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-xs">
                        <time dateTime={t.started_at}>
                          {new Date(t.started_at).toLocaleString()}
                        </time>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="mt-5">
              <EmptyState
                icon={Activity}
                title={
                  page.retained_count
                    ? "No matching requests"
                    : "No captured requests yet"
                }
              >
                {page.retained_count
                  ? "Change the filters or refresh after generating demo traffic."
                  : "Generate demo traffic above to capture three real HTTP requests and their SQL."}
              </EmptyState>
            </div>
          )}
          <div className="mt-4 flex flex-wrap items-center gap-3 text-sm">
            <Button
              variant="outline"
              size="sm"
              disabled={page.offset === 0}
              onClick={() =>
                setQuery((q) => ({
                  ...q,
                  offset: Math.max(0, q.offset - page.limit),
                }))
              }
            >
              Previous page
            </Button>
            <span>
              {page.total
                ? `${Math.min(page.offset + 1, page.total)}–${Math.min(page.offset + page.limit, page.total)} of ${page.total} matching`
                : "0 matching"}
            </span>
            <Button
              variant="outline"
              size="sm"
              disabled={page.offset + page.limit >= page.total}
              onClick={() =>
                setQuery((q) => ({ ...q, offset: q.offset + page.limit }))
              }
            >
              Next page
            </Button>
          </div>
        </>
      )}
      {detailLoading && (
        <p role="status" className="mt-8 text-sm">
          Loading request details…
        </p>
      )}
      {detailError && (
        <div className="mt-8 rounded-md border p-4">
          <p role="alert" className="text-sm text-destructive">
            {detailError}
          </p>
          <Button
            className="mt-3"
            variant="outline"
            onClick={() => setRevision((n) => n + 1)}
          >
            Retry details
          </Button>
        </div>
      )}
      {detail && <Detail key={detail.trace_id} trace={detail} />}
    </>
  );
}
