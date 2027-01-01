import { useEffect, useRef, useState } from "react";
import { Database, Play } from "lucide-react";
import { Button } from "@/components/ui/button";
import { PlanTree } from "@/components/plan-tree";
import { requestPlan, type PlanResponse } from "@/lib/plans-api";

const examples = [
  {
    name: "Filtered orders · sequential scan candidate",
    sql: "SELECT id, status FROM orders WHERE status = 'shipped' ORDER BY id LIMIT 10",
  },
  {
    name: "Product by primary key · index lookup",
    sql: "SELECT id, category, price_cents FROM plan_products WHERE id = 42",
  },
  {
    name: "Order/customer join",
    sql: "SELECT o.id, c.name FROM orders AS o JOIN customers AS c ON c.id = o.customer_id WHERE o.status = 'shipped' LIMIT 10",
  },
  {
    name: "Category count and sort",
    sql: "SELECT category, COUNT(*) FROM plan_products GROUP BY category ORDER BY category",
  },
];
export function PlanAnalysis({
  sql,
  setSql,
  invalidateProfile,
  database = "managed_demo",
  profileName,
  profileGeneration,
}: {
  invalidateProfile: () => void;
  sql: string;
  setSql: (value: string) => void;
  database?: "managed_demo" | "external";
  profileName?: string | null;
  profileGeneration?: number;
}) {
  const [result, setResult] = useState<PlanResponse | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const [previousSql, setPreviousSql] = useState(sql);
  if (sql !== previousSql) {
    setPreviousSql(sql);
    setResult(null);
    setError("");
    setLoading(false);
  }
  useEffect(() => () => controller.current?.abort(), [sql]);
  async function run() {
    controller.current?.abort();
    const current = new AbortController();
    controller.current = current;
    setLoading(true);
    setError("");
    setResult(null);
    try {
      const plan = await requestPlan(sql, current.signal, database, profileGeneration);
      if (!current.signal.aborted) setResult(plan);
    } catch (e) {
      if (!current.signal.aborted && database === "external" && e instanceof Error && e.cause === 409) {
        invalidateProfile();
      } else if (!current.signal.aborted)
        setError(e instanceof Error ? e.message : "Plan request failed.");
    } finally {
      if (!current.signal.aborted) setLoading(false);
    }
  }
  return (
    <section className="mt-6 space-y-5" aria-labelledby="plan-heading">
      <div className="rounded-lg border bg-card p-5">
        <p className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          <Database size={15} />
          {database === "managed_demo"
            ? "Managed synthetic PostgreSQL database"
            : `Development database · ${profileName ?? "active profile"}`}
        </p>
        <h2 id="plan-heading" className="mt-2 text-xl font-semibold">
          Estimated execution plan
        </h2>
        <p className="mt-2 text-sm leading-6 text-muted-foreground">
          This explicit action requests PostgreSQL EXPLAIN JSON. It plans an
          allowlisted SELECT without executing it. Use one supported base-table query,
          simple filters/joins/grouping and supported aggregates. Placeholders
          need safe synthetic values. This input and the SQL editor above share one query.
        </p>
        <label
          className="mt-4 block text-sm font-medium"
          htmlFor="plan-example"
        >
          {database === "managed_demo"
            ? "Synthetic plan examples"
            : "Managed demo examples are unavailable for this profile"}
        </label>
        <select
          id="plan-example"
          className="mt-1 w-full rounded-md border bg-card p-2"
          value={examples.findIndex((x) => x.sql === sql)}
          disabled={database === "external"}
          onChange={(e) => setSql(examples[Number(e.target.value)]?.sql ?? "")}
        >
          <option value={-1}>Choose a demo query</option>
          {examples.map((x, i) => (
            <option key={x.name} value={i}>
              {x.name}
            </option>
          ))}
        </select>
        <label className="mt-4 block text-sm font-medium" htmlFor="plan-sql">
          SQL input · read-only estimated plan
        </label>
        <textarea
          id="plan-sql"
          className="mt-1 min-h-40 w-full resize-y rounded-md border bg-background p-3 font-mono text-sm"
          maxLength={16000}
          value={sql}
          onChange={(e) => setSql(e.target.value)}
          aria-describedby="plan-sql-help"
        />
        <p id="plan-sql-help" className="text-xs text-muted-foreground">
          {new TextEncoder().encode(sql).length} UTF-8 bytes · maximum 8,000 ·
          literals are bound before planning.
        </p>
        <Button
          className="mt-3"
          onClick={() => void run()}
          disabled={
            loading ||
            !sql.trim() ||
            new TextEncoder().encode(sql).length > 8000
          }
        >
          <Play size={15} />
          {loading ? "Requesting estimated plan…" : "Get estimated plan"}
        </Button>
        <p role="status" className="mt-2 text-sm">
          {loading ? "Planning query; SQL is not executed." : ""}
        </p>
        {error && (
          <p role="alert" className="mt-3 text-sm text-destructive">
            {error} {database === "managed_demo" && "For your own tables, select the external database context above."}
          </p>
        )}
      </div>
      {result && (
        <div className="space-y-5">
          <div className="rounded-lg border bg-card p-5">
            <p className="font-semibold">
              Estimated plan · {result.profile_name ?? "managed synthetic demo"} · PostgreSQL {result.postgres_version}
            </p>
            <p className="mt-2 text-sm">
              {result.node_count} node{result.node_count === 1 ? "" : "s"} ·{" "}
              {result.findings.length} finding
              {result.findings.length === 1 ? "" : "s"}
            </p>
            <dl className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <dt className="text-xs text-muted-foreground">
                  Root startup cost · planner units
                </dt>
                <dd>{result.root_startup_cost ?? "unavailable"}</dd>
              </div>
              <div>
                <dt className="text-xs text-muted-foreground">
                  Root total cost · planner units
                </dt>
                <dd>{result.root_total_cost ?? "unavailable"}</dd>
              </div>
              <div>
                <dt className="text-xs text-muted-foreground">
                  Estimated output rows · not actual
                </dt>
                <dd>{result.root_estimated_rows ?? "unavailable"}</dd>
              </div>
            </dl>
            {result.warnings.map((w) => (
              <p key={w} className="mt-3 text-xs leading-5 text-warning">
                {w}
              </p>
            ))}
          </div>
          <div className="rounded-lg border bg-card p-5">
            <h3 className="mb-4 font-semibold">PostgreSQL plan tree</h3>
            <PlanTree root={result.root} />
          </div>
          <div className="rounded-lg border bg-card">
            <h3 className="border-b p-5 font-semibold">
              Estimated plan findings · {result.findings.length}
            </h3>
            {result.findings.length === 0 && (
              <p className="p-5 text-sm">
                No findings from the current estimated-plan rules. This does not
                establish that the query is fast or optimal.
              </p>
            )}
            {result.findings.map((f) => (
              <details
                key={f.finding_id}
                id={`finding-${f.finding_id}`}
                className="border-b p-4"
              >
                <summary className="cursor-pointer text-sm font-semibold">
                  {f.title}
                  <span className="ml-2 text-xs font-normal">
                    Severity {f.severity} · Confidence {f.confidence}
                  </span>
                </summary>
                <div className="mt-3 space-y-3 text-sm">
                  <p>{f.description}</p>
                  <ul className="list-disc pl-5">
                    {f.evidence.map((x) => (
                      <li key={x}>{x}</li>
                    ))}
                  </ul>
                  <p>
                    <strong>Investigate:</strong> {f.recommendation}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Missing evidence: {f.missing_evidence.join(" ")}
                  </p>
                  {f.node_ids.map((id) => (
                    <Button
                      key={id}
                      variant="outline"
                      size="sm"
                      onClick={() => {
                        document
                          .getElementById(id)
                          ?.scrollIntoView({ block: "center" });
                        document
                          .getElementById(id)
                          ?.querySelector("button")
                          ?.focus();
                      }}
                    >
                      Inspect plan node {id}
                    </Button>
                  ))}
                </div>
              </details>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
