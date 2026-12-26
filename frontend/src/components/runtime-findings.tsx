import { AlertTriangle, ListTree } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { RuntimeAnalysis, SQLTrace } from "@/lib/traces-api";

const ms = (value: number) => `${value.toFixed(3)} ms`;
const labels: Record<string, string> = {
  potential_nplus1: "Potential N+1",
  repeated_query: "Repeated query",
  slow_execution: "Slow execution",
  high_cumulative_cost: "High cumulative cost",
  execution_count: "Executions",
  cumulative_ms: "Cumulative SQL",
  mean_ms: "Mean SQL",
  failed_count: "Failed executions",
  sql_duration_share: "Share of recorded SQL",
  duration_ms: "Cursor duration",
  successful: "Successful (1=yes, 0=no)",
  repeat_min: "Repetition minimum",
  nplus_min: "N+1 lookup minimum",
  slow_ms: "Slow threshold",
  max_findings: "Finding limit",
};
function metric(key: string, value: number) {
  return key.endsWith("_ms")
    ? ms(value)
    : key === "sql_duration_share"
      ? `${(value * 100).toFixed(1)}%`
      : String(value);
}
function EventLinks({ orders }: { orders: number[] }) {
  return (
    <div className="flex flex-wrap gap-2" aria-label="Associated SQL events">
      {orders.map((order) => (
        <Button
          key={order}
          variant="outline"
          size="sm"
          onClick={() => {
            const event = document.getElementById(
              `sql-event-${order}`,
            ) as HTMLDetailsElement | null;
            if (event) {
              event.open = true;
              event.querySelector("summary")?.focus();
              event.scrollIntoView({ block: "center" });
            }
          }}
        >
          Inspect query {order}
        </Button>
      ))}
    </div>
  );
}
export function RuntimeFindings({
  analysis,
  queries,
}: {
  analysis?: RuntimeAnalysis;
  queries: SQLTrace[];
}) {
  return (
    <section
      className="min-w-0 border-b p-5"
      aria-labelledby="runtime-findings"
    >
      <h3
        id="runtime-findings"
        className="flex items-center gap-2 font-semibold"
      >
        <AlertTriangle size={18} aria-hidden="true" />
        Runtime Findings
      </h3>
      <p className="mt-2 text-xs leading-5 text-muted-foreground">
        Post-capture observations from retained events. Severity describes
        potential impact; confidence describes evidence strength. These are
        distinct from static SQL analysis and future execution-plan
        verification.
      </p>
      {!analysis ? (
        <p className="mt-3 text-sm">
          Runtime analysis is unavailable for this response. Captured events
          remain below.
        </p>
      ) : (
        <>
          <p className="mt-3 text-sm">
            {analysis.finding_count}{" "}
            {analysis.finding_count === 1 ? "finding" : "findings"} ·{" "}
            {analysis.groups.length}{" "}
            {analysis.groups.length === 1 ? "query group" : "query groups"} ·
            Analysis {analysis.status}
          </p>
          {analysis.incomplete_reasons.length > 0 && (
            <div role="note" className="mt-3 rounded-md border p-3 text-sm">
              <strong>Incomplete analysis</strong>
              <ul className="mt-2 list-disc space-y-1 pl-5">
                {analysis.incomplete_reasons.map((reason) => (
                  <li key={reason}>{reason}</li>
                ))}
              </ul>
              <p className="mt-2">
                Findings use retained evidence only. {analysis.omitted_findings}{" "}
                additional findings omitted.
              </p>
            </div>
          )}
          {analysis.findings.length === 0 &&
            analysis.status !== "unavailable" && (
              <p className="mt-4 text-sm">
                No runtime findings detected using the current thresholds. This
                does not establish that the request is fully optimized.
              </p>
            )}
          <div className="mt-4 divide-y rounded-md border empty:hidden">
            {analysis.findings.map((finding) => (
              <details
                key={finding.finding_id}
                data-finding
                className="min-w-0 p-4"
              >
                <summary className="cursor-pointer text-sm">
                  <span className="font-semibold">{finding.title}</span>
                  <span className="mt-2 block text-xs text-muted-foreground">
                    Severity: {finding.severity} · Confidence:{" "}
                    {finding.confidence} · {labels[finding.category]}
                  </span>
                </summary>
                <div className="mt-4 space-y-4 text-sm">
                  <p>{finding.description}</p>
                  {finding.category === "potential_nplus1" && (
                    <p>
                      Look for one related lookup per parent. Compare query
                      counts for the same returned records before changing how
                      relations load.
                    </p>
                  )}
                  {finding.category === "repeated_query" && (
                    <p>
                      Repeated shapes can add round trips. A fingerprint cannot
                      tell whether parameters matched or work was redundant.
                      Check the call sites.
                    </p>
                  )}
                  {finding.category === "slow_execution" && (
                    <p>
                      Cursor time crossed the configured threshold. It covers
                      only part of the request. Compare similar captures and
                      inspect the estimated plan separately.
                    </p>
                  )}
                  <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    {Object.entries(finding.observed).map(([key, value]) => (
                      <div key={key}>
                        <dt className="text-xs text-muted-foreground">
                          {labels[key] ?? key}
                        </dt>
                        <dd className="mt-1 font-mono">{metric(key, value)}</dd>
                      </div>
                    ))}
                  </dl>
                  <div>
                    <h4 className="font-semibold">Supporting evidence</h4>
                    <ul className="mt-2 list-disc space-y-2 pl-5">
                      {finding.evidence.map((text) => (
                        <li key={text}>{text}</li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <h4 className="font-semibold">Investigate next</h4>
                    <p className="mt-2">{finding.recommendation}</p>
                  </div>
                  <EventLinks orders={finding.event_orders} />
                  <details>
                    <summary className="cursor-pointer font-medium">
                      Thresholds, missing evidence and rule details
                    </summary>
                    <div className="mt-3 space-y-3 text-xs leading-5">
                      <p>
                        {Object.entries(finding.thresholds)
                          .map(([k, v]) => `${labels[k] ?? k}: ${metric(k, v)}`)
                          .join(" · ")}
                      </p>
                      <ul className="list-disc space-y-2 pl-5">
                        {finding.limitations.map((text) => (
                          <li key={text}>{text}</li>
                        ))}
                      </ul>
                      <p className="break-all font-mono">
                        {finding.rule_id} · {finding.rule_version}
                        <br />
                        Fingerprint: {finding.fingerprint ?? "Unavailable"}
                        <br />
                        Version: {finding.fingerprint_version ?? "Unavailable"}
                      </p>
                    </div>
                  </details>
                </div>
              </details>
            ))}
          </div>
          <details className="mt-4 min-w-0" data-groups>
            <summary className="cursor-pointer text-sm font-semibold">
              <ListTree className="mr-2 inline" size={16} aria-hidden="true" />
              Query groups ({analysis.groups.length})
            </summary>
            <div className="mt-3 divide-y rounded-md border">
              {analysis.groups.map((group, index) => (
                <details
                  data-group
                  key={group.group_id}
                  className="min-w-0 p-4"
                >
                  <summary className="cursor-pointer text-sm">
                    Group {index + 1} · {group.execution_count} executions ·{" "}
                    {ms(group.cumulative_ms)} cumulative
                  </summary>
                  <div className="mt-4 space-y-3 text-xs leading-5">
                    <pre className="max-h-48 overflow-y-auto whitespace-pre-wrap break-all rounded-md bg-muted p-3">
                      {queries.find(
                        (q) => q.order === group.representative_order,
                      )?.statement ?? "Sanitized SQL unavailable"}
                    </pre>
                    <p>
                      Mean {ms(group.mean_ms)} · Min {ms(group.minimum_ms)} ·
                      Max {ms(group.maximum_ms)}
                      <br />
                      {group.successful_count} succeeded · {group.failed_count}{" "}
                      failed · SQL share{" "}
                      {group.sql_duration_share === null
                        ? "unavailable (zero total)"
                        : `${(group.sql_duration_share * 100).toFixed(1)}%`}
                      <br />
                      First / last order: {group.first_order} /{" "}
                      {group.last_order}
                    </p>
                    <p>
                      Cumulative cursor durations may overlap. They are not
                      exclusive wall time or predicted latency savings.
                    </p>
                    <p className="break-all font-mono">
                      Fingerprint:{" "}
                      {group.fingerprint ??
                        "Unavailable; not grouped with other events"}
                      <br />
                      Version: {group.fingerprint_version ?? "Unavailable"}
                    </p>
                    <p className="break-all">
                      Source:{" "}
                      {group.sources.length
                        ? group.sources
                            .map((s) => `${s.file}:${s.line} · ${s.function}`)
                            .join("; ")
                        : "Not captured (opt-in)."}
                    </p>
                    {group.suppression_reason && (
                      <p>{group.suppression_reason}</p>
                    )}
                    <EventLinks orders={group.event_orders} />
                  </div>
                </details>
              ))}
            </div>
          </details>
          <p className="mt-4 break-words text-xs leading-5 text-muted-foreground">
            {analysis.engine_version} · Repetition ≥{" "}
            {analysis.thresholds.repeat_min} · N+1 lookups ≥{" "}
            {analysis.thresholds.nplus_min} · Slow ≥{" "}
            {ms(analysis.thresholds.slow_ms)} · Cumulative ≥{" "}
            {ms(analysis.thresholds.cumulative_ms)} · Maximum{" "}
            {analysis.thresholds.max_findings} findings. Heuristic thresholds,
            not universal performance standards.
          </p>
        </>
      )}
    </section>
  );
}
