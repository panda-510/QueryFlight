import { useEffect, useRef, useState } from "react";
import { GitCompareArrows } from "lucide-react";
import { Button } from "@/components/ui/button";
import { errorMessage, get } from "@/lib/api";
import { getTrace, type TraceDetail } from "@/lib/traces-api";

type OrderResult = {
  id: number;
  items: { product_id: number; quantity: number; unit_price_cents: number }[];
};
type DemoResponse = { trace_id: string | null; orders?: OrderResult[] };
type Comparison = {
  orders: number;
  lazy: TraceDetail;
  eager: TraceDetail;
  healthy: TraceDetail;
};
export function RuntimeComparison({
  disabled,
  onBusy,
  onSelect,
}: {
  disabled: boolean;
  onBusy: (busy: boolean) => void;
  onSelect: (id: string) => void;
}) {
  const [result, setResult] = useState<Comparison | null>(null);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const controller = useRef<AbortController | null>(null);
  useEffect(() => () => controller.current?.abort(), []);
  async function run() {
    if (controller.current || disabled) return;
    const active = new AbortController();
    controller.current = active;
    onBusy(true);
    setResult(null);
    setError("");
    try {
      async function capture(name: string) {
        setStatus(`Capturing ${name}…`);
        const body = await get<DemoResponse>(
          `/api/runtime-demo/${name}`,
          active.signal,
        );
        if (!body.trace_id)
          throw new Error(
            "Capture is unavailable or at capacity. Retry when the local demo is idle.",
          );
        const trace = await getTrace(body.trace_id, active.signal);
        if (trace.dropped_queries || trace.outcome !== "completed")
          throw new Error(
            "Comparison capture is incomplete. Restore the default trace query limit and retry.",
          );
        return { body, trace };
      }
      const lazy = await capture("orders-lazy");
      const eager = await capture("orders-eager");
      const healthy = await capture("healthy");
      if (
        !lazy.body.orders?.length ||
        JSON.stringify(lazy.body.orders) !== JSON.stringify(eager.body.orders)
      )
        throw new Error(
          "The operations did not return equivalent nonempty results. Check the seeded fixture before comparing.",
        );
      if (!active.signal.aborted) {
        setResult({
          orders: lazy.body.orders.length,
          lazy: lazy.trace,
          eager: eager.trace,
          healthy: healthy.trace,
        });
        setStatus("Comparison captured from three real local requests.");
        onSelect(lazy.trace.trace_id);
      }
    } catch (cause) {
      if (!active.signal.aborted) {
        setError(errorMessage(cause));
        setStatus("");
      }
    } finally {
      controller.current = null;
      if (!active.signal.aborted) onBusy(false);
    }
  }
  return (
    <section
      aria-labelledby="comparison-heading"
      className="mt-5 min-w-0 rounded-lg border bg-card p-5"
    >
      <h2 id="comparison-heading" className="text-base font-semibold">
        See relationship loading in action
      </h2>
      <p className="mt-2 text-sm leading-6 text-muted-foreground">
        Run the same five-order read with lazy loading, then eager loading, plus
        a healthy control. Inspect captured findings and compare actual SQL
        counts. Synthetic data only; no writes.
      </p>
      <Button
        className="mt-4 h-auto min-h-9 whitespace-normal text-left"
        variant="outline"
        onClick={run}
        disabled={disabled}
      >
        <GitCompareArrows size={16} aria-hidden="true" />
        Compare lazy and eager loading
      </Button>
      <p role="status" className="mt-3 text-sm">
        {status}
      </p>
      {error && (
        <p role="alert" className="mt-3 text-sm text-destructive">
          {error}
        </p>
      )}
      {result && (
        <div
          className="mt-4 space-y-3 text-sm"
          aria-label="Captured comparison results"
        >
          <p className="font-medium">
            Equivalent results verified: {result.orders} orders and their items.
          </p>
          <dl className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            {(
              [
                ["Lazy", result.lazy],
                ["Eager", result.eager],
                ["Healthy", result.healthy],
              ] as const
            ).map(([label, trace]) => (
              <div key={label}>
                <dt className="text-muted-foreground">{label}</dt>
                <dd className="mt-1 font-mono">
                  {trace.query_count} recorded SQL queries
                </dd>
                <Button
                  variant="link"
                  size="sm"
                  className="px-0"
                  onClick={() => onSelect(trace.trace_id)}
                >
                  Inspect {label.toLowerCase()} trace
                </Button>
              </div>
            ))}
          </dl>
          <p>
            {result.lazy.query_count > result.eager.query_count
              ? `${result.lazy.query_count - result.eager.query_count} fewer SQL executions observed with eager loading.`
              : "No SQL execution-count reduction observed in this capture."}{" "}
            This is a count comparison, not a latency benchmark or predicted
            savings.
          </p>
          <p className="text-xs text-muted-foreground">
            Traces remain in memory and may be evicted. Repeat the comparison
            after a restart or eviction.
          </p>
        </div>
      )}
    </section>
  );
}
