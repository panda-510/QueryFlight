import {read,save} from "@/lib/vault";
import { drafts, readSetting, saveSetting, useUnloadWarning } from "@/lib/workspace";
import { Theme } from "@/lib/theme";
import { useContext, useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import CodeMirror, { EditorView } from "@uiw/react-codemirror";
import { sql, PostgreSQL } from "@codemirror/lang-sql";
import { Braces, Play, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/empty-state";
import { analyzeSql, type Analysis, type Finding } from "@/lib/analysis-api";
import { errorMessage } from "@/lib/api";
import { PlanAnalysis } from "@/components/plan-analysis";
import {
  analyzeWithSchema,
  getDatabaseStatus,
  type ProfileStatus,
  type SchemaAnalysis,
} from "@/lib/database-api";

const examples = [
  { name: "Select an example", sql: "" },
  {
    name: "Filtered orders",
    sql: "SELECT id, status\nFROM orders\nWHERE customer_id = 3\nORDER BY id\nLIMIT 20;",
  },
  {
    name: "Patterns to inspect",
    sql: "SELECT *\nFROM customers\nWHERE LOWER(name) LIKE '%demo%'\nORDER BY id\nLIMIT 20 OFFSET 12000;",
  },
  {
    name: "CTE and window function",
    sql: "WITH totals AS (\n  SELECT customer_id, COUNT(*) AS order_count\n  FROM orders\n  GROUP BY customer_id\n  HAVING COUNT(*) > 1\n)\nSELECT customer_id, order_count,\n       RANK() OVER (ORDER BY order_count DESC) AS rank\nFROM totals\nORDER BY order_count DESC;",
  },
  { name: "Write safety", sql: "UPDATE orders SET status = 'shipped';" },
];
const editorExtensions = [
  EditorView.cspNonce.of(document.querySelector<HTMLMetaElement>('meta[name="editor-style"]')?.content ?? ""),
  sql({ dialect: PostgreSQL }),
  EditorView.contentAttributes.of({ "aria-label": "SQL query" }),
];
function SqlText({ children }: { children: string }) {
  return (
    <pre className="max-h-64 overflow-auto whitespace-pre-wrap break-words rounded-md border bg-background p-4 font-mono text-xs leading-6">
      {children}
    </pre>
  );
}
function FindingRow({ finding }: { finding: Finding }) {
  return (
    <details className="border-b last:border-b-0">
      <summary className="cursor-pointer px-5 py-4 text-sm font-medium focus-visible:outline-primary">
        <span className="mr-3 font-mono text-xs text-muted-foreground">
          {finding.rule_id}
        </span>
        {finding.title}
        <span className="ml-3 text-xs font-normal text-muted-foreground">
          {finding.certainty === "structural"
            ? "Structural observation"
            : "Potential concern"}
        </span>
      </summary>
      <div className="space-y-4 px-5 pb-5 text-sm leading-6">
        <p>{finding.explanation}</p>
        <p className="text-muted-foreground">{finding.evidence}</p>
        <SqlText>{finding.sql_fragment}</SqlText>
        {finding.location && (
          <p className="text-xs text-muted-foreground">
            Parser token anchor: line {finding.location.line}, ending column{" "}
            {finding.location.column}.
          </p>
        )}
        <div>
          <h4 className="font-semibold">Recommended next step</h4>
          <p>{finding.recommendation}</p>
        </div>
        <p className="text-xs text-warning">
          Not runtime verified · No SQL was executed
        </p>
      </div>
    </details>
  );
}
export function Analyzer() {
  const theme = useContext(Theme);
  const location = useLocation();
  const candidate: unknown = location.state?.runtimeSql;
  const runtimeSql =
    typeof candidate === "string" && candidate.length <= 4096 ? candidate : "";
  const [source, setSource] = useState(() =>
    runtimeSql || drafts.sql || examples[Number(readSetting("example", /^[1-4]$/))]?.sql || read<string>("publicSQL","")
  );
  const example = Math.max(0, examples.findIndex(item => item.sql === source)).toString();
  useUnloadWarning(!!source && example === "0" && source !== runtimeSql);
  useEffect(() => {
    drafts.sql = source;
    saveSetting("example", example === "0" ? "" : example);
  }, [source, example]);
  const [showPlan, setShowPlan] = useState(false);
  const [databaseContext, setDatabaseContext] = useState<"managed_demo" | "external">("managed_demo");
  const [profile, setProfile] = useState<ProfileStatus | null>(null);
  const [schemaResult, setSchemaResult] = useState<SchemaAnalysis | null>(null);
  const [schemaLoading, setSchemaLoading] = useState(false);
  const [schemaError, setSchemaError] = useState("");
  const [result, setResult] = useState<Analysis | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const schemaController = useRef<AbortController | null>(null);
  const generation = useRef(0);
  useEffect(() => {
    const request = new AbortController();
    void getDatabaseStatus(request.signal).then(setProfile).catch(() => undefined);
    return () => {
      request.abort();
      controller.current?.abort();
      schemaController.current?.abort();
    };
  }, []);
  function edit(value: string) {
    generation.current += 1;
    controller.current?.abort();
    schemaController.current?.abort();
    setSource(value);
    setResult(null);
    setSchemaResult(null);
    setSchemaError("");
    setError(null);
    setLoading(false);
    setSchemaLoading(false);
  }
  async function analyze() {
    const current = ++generation.current;
    controller.current?.abort();
    const request = new AbortController();
    controller.current = request;
    setLoading(true);
    setResult(null);
    setError(null);
    try {
      const data = await analyzeSql(source, request.signal);
      if (current === generation.current && !request.signal.aborted)
        setResult(data);
    } catch (cause) {
      if (current === generation.current && !request.signal.aborted)
        setError(errorMessage(cause));
    } finally {
      if (current === generation.current && !request.signal.aborted)
        setLoading(false);
    }
  }
  function invalidateProfile() {
    schemaController.current?.abort();
    setSchemaLoading(false);
    setShowPlan(false);
    setProfile(null);
    setSchemaResult(null);
    setSchemaError("The active profile is unavailable or changed. Reload to select the current connection.");
  }
  async function analyzeAgainstSchema() {
    if (!profile?.connected) return;
    schemaController.current?.abort();
    const request = new AbortController();
    schemaController.current = request;
    setSchemaLoading(true);
    setSchemaError("");
    setSchemaResult(null);
    try {
      const data = await analyzeWithSchema(source, profile.generation, request.signal);
      if (!request.signal.aborted) setSchemaResult(data);
    } catch (cause) {
      if (!request.signal.aborted && cause instanceof Error && cause.cause === 409) {
        invalidateProfile();
      } else if (!request.signal.aborted)
        setSchemaError(cause instanceof Error ? cause.message : "Schema analysis failed.");
    } finally {
      if (!request.signal.aborted) setSchemaLoading(false);
    }
  }
  const bytes = new TextEncoder().encode(source).length;
  const tooLarge = bytes > 32000;
  return (
    <>
      <p className="mb-3 text-xs font-semibold uppercase tracking-widest text-muted-foreground">
        PostgreSQL · Static analysis
      </p>
      <h1 className="text-3xl font-semibold tracking-tight">SQL Analyzer</h1>
      {source.trim() && <Link className="text-sm underline" to="/experiments" onClick={() => { drafts.experiment = source; }}>Test this query on synthetic data</Link>}
      {source.trim() && <Link className="ml-3 text-sm underline" to="/scale-lab" onClick={() => { drafts.scale = source; }}>Compare scales</Link>}
      {runtimeSql && (
        <p className="mt-4 rounded-md border bg-accent p-4 text-sm" role="note">
          Captured sanitized SQL · Runtime duration is an observation; findings
          here are static only. No original values are restored and nothing is
          executed. If this representation cannot be parsed, its sanitized
          placeholders may not be supported; do not substitute sensitive values.
        </p>
      )}
      <p className="mt-3 max-w-2xl text-sm leading-6 text-muted-foreground">
        Understand a query’s structure and inspect evidence-backed observations
        before running it.
      </p>
      <div className="mt-6 flex items-start gap-3 rounded-lg border bg-card p-4 text-sm leading-6">
          <ShieldCheck
          className="mt-1 shrink-0 text-success"
          size={18}
          aria-hidden="true"
        />
        <p>
          Static SQL analysis is parser-only and works without a database. Schema
          observations read catalog metadata only. Estimated plans are a separate
          explicit action and never execute the submitted query.
        </p>
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-3 rounded-lg border bg-card p-4">
        <label htmlFor="database-context" className="text-sm font-medium">Database context</label>
        <select
          id="database-context"
          value={databaseContext}
          onChange={(event) => {
            const context = event.target.value as "managed_demo" | "external";
            schemaController.current?.abort();
            setDatabaseContext(context);
            setSchemaLoading(false);
            setShowPlan(false);
            setSchemaResult(null);
            setSchemaError("");
          }}
          className="max-w-full rounded-md border bg-background p-2 text-sm"
        >
          <option value="managed_demo">Managed synthetic demo</option>
          {databaseContext === "external" && !profile && <option value="external" disabled>External profile unavailable</option>}
          {profile?.configured && <option value="external">{profile.profile} · development database</option>}
        </select>
        {databaseContext === "external" && (
          <span className="text-xs text-muted-foreground">
            {profile?.connected ? `Read-only · ${profile.database} · PostgreSQL ${profile.postgres_version}` : "Not connected · activate in Database Explorer"}
          </span>
        )}
        {databaseContext === "managed_demo" && profile?.connected && (
          <span className="text-xs text-muted-foreground">
            {profile.profile} is connected. Select it above to plan against your own tables.
          </span>
        )}
        {databaseContext === "external" && profile?.connected && (
          <span className="text-xs text-muted-foreground">
            {profile.plan_available ? "Estimated planning authorized" : "Metadata only"}
          </span>
        )}
        {databaseContext === "external" && !profile?.connected && (
          <Link className="text-sm text-link underline" to="/database">Open Database Explorer</Link>
        )}
      </div>
      <section
        className="mt-6 min-w-0 overflow-hidden rounded-lg border bg-card"
        aria-labelledby="sql-input-heading"
      >
        <div className="flex flex-wrap items-center justify-between gap-4 border-b p-5">
          <h2 id="sql-input-heading" className="text-sm font-semibold">
            Query input
          </h2>
          <div className="flex flex-wrap items-center gap-3">
            <label
              htmlFor="sql-example"
              className="text-xs text-muted-foreground"
            >
              Synthetic examples
            </label>
            <select
              id="sql-example"
              value={example}
              onChange={(e) => {
                edit(examples[Number(e.target.value)].sql);
              }}
              className="max-w-full rounded-md border bg-card p-2 text-sm"
            >
              {examples.map((item, i) => (
                <option value={i} key={item.name}>
                  {item.name}
                </option>
              ))}
            </select>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2 px-5 py-2 text-xs text-muted-foreground">Custom edits stay in memory. Save only synthetic SQL without secrets.
        <Button size="sm" variant="outline" disabled={!source} onClick={()=>{if(window.confirm("Save this public SQL in this browser, replacing any saved draft?"))void save("publicSQL",source)}}>Save public SQL</Button>
        <Button size="sm" variant="ghost" onClick={()=>{if(window.confirm("Remove the saved SQL draft?"))void save("publicSQL",undefined)}}>Forget saved SQL</Button></div>
        <CodeMirror
          value={source}
          onChange={(value) => {
            edit(value);
          }}
          extensions={editorExtensions}
          height="260px"
          theme={theme}
          placeholder="Enter one PostgreSQL statement…"
          basicSetup={{
            lineNumbers: true,
            foldGutter: false,
            highlightActiveLine: false,
          }}
        />
        <div className="flex flex-wrap items-center justify-between gap-3 border-t p-4">
          <p
            className={`text-xs ${tooLarge ? "text-destructive" : "text-muted-foreground"}`}
          >
            {bytes.toLocaleString()} / 32,000 UTF-8 bytes · One statement
          </p>
          <div className="flex flex-wrap gap-2">
            <Button
              onClick={() => void analyze()}
              disabled={loading || !source.trim() || tooLarge}
            >
              <Play aria-hidden="true" />
              {loading ? "Analyzing…" : "Analyze SQL"}
            </Button>
            {databaseContext === "external" && (
              <Button
                variant="outline"
                onClick={() => void analyzeAgainstSchema()}
                disabled={!profile?.connected || schemaLoading || !source.trim() || tooLarge}
              >
                {schemaLoading ? "Checking schema…" : "Analyze with schema"}
              </Button>
            )}
            <Button
              variant="outline"
              onClick={() => setShowPlan((value) => !value)}
              disabled={databaseContext === "external" && !profile?.plan_available}
            >
              {showPlan
                ? "Close estimated plan"
                : "Get estimated PostgreSQL plan"}
            </Button>
          </div>
        </div>
      </section>
      {databaseContext === "external" && profile && !profile.plan_available && (
        <p className="mt-3 text-sm text-muted-foreground" role="status">
          External estimated planning is disabled or the profile is not active. Metadata and schema-aware analysis remain available where connected. For a trusted development database, edit the connection in <Link className="underline" to="/database">Database Explorer</Link>, enable “Allow restricted estimated plans”, save and reconnect. Operator profiles require server configuration.
        </p>
      )}
      {showPlan && (databaseContext === "managed_demo" || profile?.plan_available) && (
        <PlanAnalysis
          key={databaseContext}
          sql={source}
          setSql={edit}
          invalidateProfile={invalidateProfile}
          database={databaseContext}
          profileName={profile?.profile}
          profileGeneration={profile?.generation}
        />
      )}
      {schemaError && <p role="alert" className="mt-5 text-sm text-destructive">{schemaError}</p>}
      {schemaResult && (
        <section className="mt-6 rounded-lg border bg-card" aria-label="Schema-aware observations">
          <div className="border-b p-5">
            <h2 className="font-semibold">Schema-aware observations · {schemaResult.profile}</h2>
            <p className="mt-1 text-sm text-muted-foreground">{schemaResult.database} · Read-only catalog metadata · SQL was not executed</p>
          </div>
          <ul className="divide-y">
            {schemaResult.observations.map((item, index) => (
              <li key={`${item.code}-${index}`} className="p-5">
                <p className="font-medium">{item.title}<span className="ml-2 text-xs font-normal text-muted-foreground">{item.confidence} confidence</span></p>
                <p className="mt-2 text-sm leading-6">{item.detail}</p>
                {item.evidence.length > 0 && <p className="mt-2 break-all font-mono text-xs text-muted-foreground">Evidence: {item.evidence.join(" · ")}</p>}
              </li>
            ))}
          </ul>
          {schemaResult.limitations.map((item) => <p key={item} className="border-t p-3 text-xs leading-5 text-muted-foreground">{item}</p>)}
        </section>
      )}
      <section
        className="mt-6 min-w-0"
        aria-live="polite"
        aria-busy={loading}
        aria-label="Analysis results"
      >
        {loading && (
          <p role="status" className="rounded-lg border bg-card p-8 text-sm">
            Parsing and applying static rules…
          </p>
        )}
        {error && (
          <div
            role="alert"
            className="rounded-lg border border-destructive bg-card p-5"
          >
            <h2 className="font-semibold text-destructive">
              Analysis could not complete
            </h2>
            <p className="mt-2 text-sm">{error}</p>
            <p className="mt-2 text-xs text-muted-foreground">
              Correct the query or retry with Analyze SQL. Nothing was executed.
            </p>
          </div>
        )}
        {!loading && !error && !result && (
          <div className="rounded-lg border bg-card">
            <EmptyState icon={Braces} title="Start with a query">
              Paste synthetic SQL or choose an example. Structure, fingerprint
              and findings will appear here.
            </EmptyState>
          </div>
        )}
        {result && (
          <div className="space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-xl font-semibold">Analysis complete</h2>
              <span className="text-xs font-medium text-warning">
                Static only · Not runtime verified
              </span>
            </div>
            <div className="rounded-lg border bg-card p-5">
              <h3 className="mb-3 text-sm font-semibold">Query fingerprint</h3>
              <code className="block break-all text-xs text-link">
                {result.fingerprint}
              </code>
              <p className="my-3 text-xs text-muted-foreground">
                <span className="break-all">{result.fingerprint_version}</span>{" "}
                · Formatting and literal values normalized
              </p>
              <details>
                <summary className="cursor-pointer text-sm">
                  Normalized representation
                </summary>
                <div className="mt-3">
                  <SqlText>{result.normalized_sql}</SqlText>
                </div>
              </details>
            </div>
            <section
              className="rounded-lg border bg-card p-5"
              aria-labelledby="structure-heading"
            >
              <h3 id="structure-heading" className="text-sm font-semibold">
                Query structure
              </h3>
              <p className="mt-3 text-sm">
                {result.structure.query_type} · {result.structure.blocks.length}{" "}
                query blocks · {result.structure.ctes.length} CTEs ·{" "}
                {result.structure.subqueries.length} subqueries
              </p>
              <h4 className="mt-5 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                Table references
              </h4>
              <ul className="mt-2 space-y-2 text-sm">
                {result.structure.tables.map((table, i) => (
                  <li key={i} className="break-words font-mono text-xs">
                    {table.name}
                    {table.alias ? ` AS ${table.alias}` : ""}{" "}
                    <span className="font-sans text-muted-foreground">
                      ·{" "}
                      {table.kind === "cte_reference"
                        ? "CTE reference"
                        : "Relation reference"}
                    </span>
                  </li>
                ))}
              </ul>
              {result.structure.tables.length === 0 && (
                <p className="mt-2 text-sm text-muted-foreground">
                  No table references.
                </p>
              )}
              <h4 className="mt-5 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                Column references (not schema-resolved)
              </h4>
              <p className="mt-2 break-words font-mono text-xs leading-6">
                {result.structure.columns.join(", ") || "None"}
              </p>
              {result.structure.blocks.map((block) => (
                <details key={block.id} className="mt-4 border-t pt-4">
                  <summary className="cursor-pointer text-sm font-medium">
                    Query block {block.id} · {block.joins.length} joins
                  </summary>
                  <div className="mt-4 space-y-4">
                    {block.joins.map((join, i) => (
                      <div key={i} className="text-sm">
                        <p className="font-medium">{join.kind} join</p>
                        <SqlText>
                          {[
                            join.relation,
                            join.condition,
                            join.using.length
                              ? `USING (${join.using.join(", ")})`
                              : "",
                            ...join.column_relationships,
                          ]
                            .filter(Boolean)
                            .join("\n")}
                        </SqlText>
                      </div>
                    ))}
                    {(
                      [
                        ["Projection", block.projections],
                        ["WHERE", block.where],
                        ["Filters", block.filters],
                        ["Aggregations", block.aggregates],
                        ["Windows", block.windows],
                        ["GROUP BY", block.group_by],
                        ["HAVING", block.having],
                        ["ORDER BY", block.order_by],
                        ["LIMIT", block.limit],
                        ["OFFSET", block.offset],
                      ] as const
                    ).map(([label, value]) => {
                      const content = Array.isArray(value)
                        ? value.join("\n")
                        : value;
                      return content ? (
                        <div key={label}>
                          <h4 className="mb-2 text-xs font-semibold">
                            {label}
                          </h4>
                          <SqlText>{content}</SqlText>
                        </div>
                      ) : null;
                    })}
                  </div>
                </details>
              ))}
              {[
                ["CTEs", result.structure.ctes],
                ["Subqueries", result.structure.subqueries],
              ].map(([label, values]) =>
                Array.isArray(values) && values.length > 0 ? (
                  <details key={String(label)} className="mt-4 border-t pt-4">
                    <summary className="cursor-pointer text-sm font-medium">
                      {label}
                    </summary>
                    <SqlText>{values.join("\n\n")}</SqlText>
                  </details>
                ) : null,
              )}
              <details className="mt-4 border-t pt-4">
                <summary className="cursor-pointer text-sm font-medium">
                  Parsed AST
                </summary>
                <div className="mt-3">
                  <SqlText>
                    {JSON.stringify(result.structure.ast, null, 2)}
                  </SqlText>
                </div>
              </details>
            </section>
            <section aria-labelledby="findings-heading">
              <h3 id="findings-heading" className="mb-4 text-lg font-semibold">
                Findings · {result.findings.length}
              </h3>
              {result.findings.length === 0 && (
                <div className="rounded-lg border bg-card p-5 text-sm">
                  No findings from the supported static rules. This does not
                  prove the query is valid, safe or fast.
                </div>
              )}
              {(["high", "medium", "low", "info"] as const).map((severity) => {
                const findings = result.findings.filter(
                  (finding) => finding.severity === severity,
                );
                return findings.length ? (
                  <div
                    key={severity}
                    className="mb-4 overflow-hidden rounded-lg border bg-card"
                  >
                    <h4 className="border-b bg-background px-5 py-3 text-xs font-semibold uppercase tracking-wide">
                      {severity} · {findings.length}
                    </h4>
                    {findings.map((finding, i) => (
                      <FindingRow
                        key={`${finding.rule_id}-${i}`}
                        finding={finding}
                      />
                    ))}
                  </div>
                ) : null;
              })}
            </section>
            <details className="rounded-lg border bg-card p-5">
              <summary className="cursor-pointer text-sm font-semibold">
                Scope and limitations
              </summary>
              <ul className="mt-3 list-disc space-y-2 pl-5 text-sm leading-6 text-muted-foreground">
                {result.limitations.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </details>
          </div>
        )}
      </section>
    </>
  );
}
