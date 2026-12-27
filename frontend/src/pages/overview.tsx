import { read } from "@/lib/vault";
import { library } from "@/lib/imported";
import type { Report } from "./api-benchmark";
import { Guide, useSetupStatus } from "./guide";
import { useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  ArrowUpRight,
  Box,
  Database,
  ListOrdered,
  Play,
  RefreshCw,
  ShoppingBag,
  Terminal,
  Users,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/empty-state";
import { Status } from "@/components/status";
import { useResource, type Resource } from "@/hooks/use-resource";
import {
  errorMessage,
  getHealth,
  getOrders,
  getSummary,
  type Order,
} from "@/lib/api";

export function Overview() {
  const setup = useSetupStatus();
  const health = useResource(getHealth);
  const summary = useResource(getSummary);
  const [orders, setOrders] = useState<Resource<Order[]> | { status: "idle" }>({
    status: "idle",
  });
  const ready =
    health.resource.status === "success" &&
    health.resource.data.status === "ready";

  async function runDemo() {
    setOrders({ status: "loading" });
    try {
      setOrders({ status: "success", data: await getOrders() });
    } catch (error) {
      setOrders({ status: "error", message: errorMessage(error) });
    }
  }

  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="mb-3 text-xs font-semibold uppercase tracking-widest text-muted-foreground">
            Your local workspace
          </p>
          <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">
            Overview
          </h1>
          <p className="mt-3 max-w-2xl text-sm leading-6 text-muted-foreground">
            Test your backend at tomorrow’s scale, today.
          </p>
        </div>
        <Button
          variant="outline"
          onClick={() => {
            setup.reload();
            health.reload();
            summary.reload();
          }}
          disabled={
            health.resource.status === "loading" ||
            summary.resource.status === "loading"
          }
        >
          <RefreshCw aria-hidden="true" />
          Refresh status
        </Button>
      </div>

      <Workspace setup={setup} />
      <Guide />
      <div className="mt-6 flex flex-wrap items-center justify-between gap-3 rounded-lg border bg-card px-5 py-4">
        <p className="text-sm">
          See how a real HTTP request becomes SQL activity.
        </p>
        <Link
          to="/traces"
          className="inline-flex items-center gap-2 text-sm font-medium text-link underline"
        >
          Explore runtime demo
          <ArrowRight size={16} aria-hidden="true" />
        </Link>
      </div>
      <section
        aria-label="Service health"
        className="mt-8 flex flex-wrap items-center justify-between gap-4 rounded-lg border bg-card px-5 py-4"
      >
        <div className="flex items-center gap-3">
          <Database
            size={18}
            className="text-muted-foreground"
            aria-hidden="true"
          />
          <span className="text-sm font-medium">Local environment</span>
        </div>
        <div role="status" className="flex flex-wrap gap-x-6 gap-y-3">
          {health.resource.status === "loading" && (
            <Status state="neutral">Checking services…</Status>
          )}
          {health.resource.status === "error" && (
            <Status state="error">Health check failed</Status>
          )}
          {health.resource.status === "success" && (
            <>
              <Status
                state={health.resource.data.postgres === "ok" ? "ok" : "error"}
              >
                PostgreSQL ·{" "}
                {health.resource.data.postgres === "ok"
                  ? "Ready"
                  : "Unavailable"}
              </Status>
              <Status
                state={health.resource.data.sqlite === "ok" ? "ok" : "error"}
              >
                SQLite ·{" "}
                {health.resource.data.sqlite === "ok" ? "Ready" : "Unavailable"}
              </Status>
            </>
          )}
        </div>
      </section>
      {health.resource.status === "error" && (
        <p role="alert" className="mt-3 text-sm text-destructive">
          {health.resource.message}
        </p>
      )}
      {health.resource.status === "success" && !ready && (
        <p role="alert" className="mt-3 text-sm text-destructive">
          A database is unavailable or uninitialized. Check Compose logs, then
          refresh status.
        </p>
      )}

      <div className="mt-6 grid gap-6 xl:grid-cols-[minmax(0,1fr)_300px]">
        <div className="min-w-0 space-y-6">
          <section
            className="overflow-hidden rounded-lg border bg-card"
            aria-labelledby="start-heading"
          >
            <div className="p-6 sm:p-8">
              <div className="mb-5 inline-flex items-center gap-2 rounded-md bg-accent px-3 py-1.5 text-xs font-medium text-accent-foreground">
                <Terminal size={14} aria-hidden="true" />
                Start with a real request
              </div>
              <h2
                id="start-heading"
                className="text-2xl font-semibold tracking-tight"
              >
                Meet your test application.
              </h2>
              <p className="mt-3 max-w-lg text-sm leading-6 text-muted-foreground">
                A small, deterministic shop with customers, products, and
                orders. Send a request to your local API and inspect the
                response below.
              </p>
              <div className="my-6 flex flex-wrap items-center gap-3 rounded-md border bg-background px-4 py-3 font-mono text-xs">
                <span className="font-semibold text-success">GET</span>
                <code className="break-all">/api/demo/orders?limit=5</code>
              </div>
              <div className="flex flex-wrap items-center gap-4">
                <Button
                  onClick={() => void runDemo()}
                  disabled={orders.status === "loading" || !ready}
                >
                  <Play aria-hidden="true" />
                  {orders.status === "loading"
                    ? "Requesting orders…"
                    : "Run demo request"}
                </Button>
                <a
                  href="/docs"
                  className="inline-flex items-center gap-1 text-sm font-medium text-muted-foreground hover:text-foreground"
                >
                  Explore API docs
                  <ArrowUpRight size={15} aria-hidden="true" />
                </a>
              </div>
            </div>
            <div className="border-t bg-background px-6 py-3 text-xs leading-5 text-muted-foreground sm:px-8">
              Synthetic data only. This request does not collect traces or
              benchmark timings.
            </div>
          </section>

          <section
            className="rounded-lg border bg-card"
            aria-labelledby="response-heading"
            aria-busy={orders.status === "loading"}
          >
            <div className="flex flex-wrap items-center justify-between gap-2 border-b px-6 py-4">
              <h2 id="response-heading" className="text-sm font-semibold">
                Demo response
              </h2>
              <span className="font-mono text-xs text-muted-foreground">
                application/json
              </span>
            </div>
            {orders.status === "idle" && (
              <EmptyState
                icon={Terminal}
                title="Your first response starts here"
              >
                Run the demo request to see orders read from PostgreSQL.
              </EmptyState>
            )}
            {orders.status === "loading" && (
              <div
                role="status"
                className="p-10 text-center text-sm text-muted-foreground"
              >
                Loading orders from the local API…
              </div>
            )}
            {orders.status === "error" && (
              <div role="alert" className="p-6">
                <p className="mb-4 text-sm text-destructive">
                  {orders.message}
                </p>
                <Button variant="outline" onClick={() => void runDemo()}>
                  Retry request
                </Button>
              </div>
            )}
            {orders.status === "success" &&
              (orders.data.length === 0 ? (
                <EmptyState icon={ShoppingBag} title="No orders found">
                  The API returned an empty dataset. Check that the demo fixture
                  has been initialized.
                </EmptyState>
              ) : (
                <>
                  <div role="status" className="px-6 pt-4">
                    <Status state="ok">
                      200 OK · {orders.data.length} orders returned
                    </Status>
                  </div>
                  <div className="overflow-x-auto px-6 pb-4">
                    <table className="mt-4 w-full text-left text-sm">
                      <caption className="sr-only">
                        Orders returned from the synthetic shop, totals in US
                        dollars
                      </caption>
                      <thead>
                        <tr className="border-b text-xs text-muted-foreground">
                          <th scope="col" className="pb-3 font-medium">
                            Order
                          </th>
                          <th scope="col" className="pb-3 font-medium">
                            Customer
                          </th>
                          <th scope="col" className="pb-3 font-medium">
                            Status
                          </th>
                          <th
                            scope="col"
                            className="pb-3 text-right font-medium"
                          >
                            Total (USD)
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {orders.data.map((order) => (
                          <tr key={order.id} className="border-b last:border-0">
                            <th
                              scope="row"
                              className="py-3 pr-3 font-mono text-xs font-medium"
                            >
                              #{String(order.id).padStart(4, "0")}
                            </th>
                            <td className="py-3 pr-4">{order.customer}</td>
                            <td className="py-3 pr-4 text-xs capitalize text-muted-foreground">
                              {order.status}
                            </td>
                            <td className="py-3 text-right font-mono text-xs">
                              {(order.total_cents / 100).toFixed(2)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              ))}
          </section>
        </div>

        <aside className="min-w-0 space-y-6" aria-label="Demo details">
          <section
            className="rounded-lg border bg-card p-6"
            aria-labelledby="fixture-heading"
          >
            <div className="mb-2 flex items-center justify-between">
              <h2 id="fixture-heading" className="text-sm font-semibold">
                The demo dataset
              </h2>
              <Box
                size={18}
                className="text-muted-foreground"
                aria-hidden="true"
              />
            </div>
            <p className="text-xs leading-5 text-muted-foreground">
              Current row counts from PostgreSQL.
            </p>
            {summary.resource.status === "loading" && (
              <p role="status" className="py-8 text-sm text-muted-foreground">
                Loading dataset…
              </p>
            )}
            {summary.resource.status === "error" && (
              <div role="alert" className="pt-5 text-sm">
                <p className="mb-4 text-destructive">
                  {summary.resource.message}
                </p>
                <Button variant="outline" onClick={summary.reload}>
                  Retry dataset
                </Button>
              </div>
            )}
            {summary.resource.status === "success" && (
              <>
                <dl className="my-4 divide-y">
                  {(
                    [
                      ["Products", summary.resource.data.products, Box],
                      ["Customers", summary.resource.data.customers, Users],
                      ["Orders", summary.resource.data.orders, ShoppingBag],
                      [
                        "Order items",
                        summary.resource.data.order_items,
                        ListOrdered,
                      ],
                    ] as const
                  ).map(([label, count, Icon]) => (
                    <div
                      key={label}
                      className="flex items-center justify-between py-4"
                    >
                      <dt className="flex items-center gap-3 text-sm text-muted-foreground">
                        <Icon size={16} aria-hidden="true" />
                        {label}
                      </dt>
                      <dd className="font-mono text-lg font-medium">
                        {count.toLocaleString()}
                      </dd>
                    </div>
                  ))}
                </dl>
                <div className="border-t pt-4">
                  <Status
                    state={
                      summary.resource.data.fixture_version ? "ok" : "neutral"
                    }
                  >
                    {summary.resource.data.fixture_version ??
                      "Fixture not initialized"}
                  </Status>
                  <p className="mt-2 text-xs leading-5 text-muted-foreground">
                    Fixed fixture · USD prices
                    <br />
                    No production data or external API keys.
                  </p>
                </div>
              </>
            )}
          </section>
        </aside>
      </div>
    </>
  );
}

function Workspace({ setup }: { setup: ReturnType<typeof useSetupStatus> }) {
  const { origins } = setup;
  const expired = origins?.stale?.length ?? 0;
  const approved = Object.keys(origins?.targets ?? {}).filter(
    (o) => !origins?.stale?.includes(o),
  ).length;
  const runs = read<Report[]>("runs", []).slice(0, 3);
  const gate = read<{
    state: string;
    metrics: { name: string; state: string }[];
  } | null>("gate", null);
  const experiment = read<{ result: { outcome: string } } | null>(
    "experiment",
    null,
  );
  const last = runs[0];
  const [to, action] = setup.loading
    ? ["", "Checking setup…"]
    : setup.unavailable
      ? ["/connections", "Review unavailable connections"]
      : origins?.damaged || expired
        ? ["/collections", "Review expired or damaged approvals"]
        : last?.measured.failed
          ? [
              "/baselines#measurements",
              "Open the failed measurement in Baselines",
            ]
          : last
            ? ["/baselines#measurements", "Compare a saved measurement"]
            : approved
              ? ["/benchmarks", "Configure a benchmark"]
              : setup.connected
                ? ["/database", "Inspect the connected schema"]
                : setup.captured
                  ? ["/traces", "Review captured queries"]
                  : library.collections.length
                    ? ["/collections", "Authorize a test origin"]
                    : ["/traces", "Capture a demo trace"];
  return (
    <section
      aria-label="Workspace snapshot"
      className="mt-6 divide-y rounded-lg border bg-card text-sm [overflow-wrap:anywhere]"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
        <h2 className="font-semibold">Setup status</h2>
        {to ? (
          <Link
            className="font-medium text-link underline"
            to={to}
            state={to.startsWith("/baselines") ? { run: last.id } : undefined}
          >
            {action} →
          </Link>
        ) : (
          <span role="status">{action}</span>
        )}
      </div>
      <dl className="grid gap-4 p-5 sm:grid-cols-3">
        {[
          ["Database profile", setup.db, "/database"],
          [
            "Browser API setup",
            setup.error
              ? "Approvals unavailable"
              : !origins
                ? "Checking approvals…"
                : origins.damaged
                  ? "Approval data damaged"
                  : approved +
                    " approved · " +
                    expired +
                    " expired · " +
                    library.collections.length +
                    " collections",
            "/collections",
          ],
          ["Local instrumentation", setup.trace, "/traces"],
        ].map(([label, value, url]) => (
          <div key={label}>
            <dt>
              <Link className="text-link underline" to={url}>
                {label}
              </Link>
            </dt>
            <dd className="mt-1">{value}</dd>
          </div>
        ))}
      </dl>
      <div className="space-y-2 p-5">
        <p className="text-xs text-muted-foreground">
          {setup.loading
            ? "Checking onboarding progress…"
            : setup.unavailable || origins?.damaged
              ? "Setup could not be fully verified."
              : setup.connected || approved || setup.captured
                ? "Initial setup complete for at least one path."
                : "Choose a path to finish setup."}{" "}
          Each integration is optional. Status reflects the last check. The
          server rechecks approvals on use. Local capture cannot verify another
          process.
        </p>
        <h3 className="font-medium">Recent results in this browser</h3>
        {!runs.length && (
          <p className="text-muted-foreground">
            No saved HTTP measurements yet.
          </p>
        )}
        {runs.map(({ id, plan, measured: m }) => (
          <Link
            key={id}
            to="/baselines#measurements"
            state={{ run: id }}
            className="flex flex-wrap justify-between gap-2 text-link underline"
          >
            <span>
              {plan.method} {plan.endpoint_id} · {id.slice(0, 8)}
            </span>
            <span className="tabular-nums">
              {m.successful} of {m.completed} succeeded · {m.failed} failed
              {m.rate_limited ? " · " + m.rate_limited + " rate limited" : ""}
            </span>
          </Link>
        ))}
        {gate && (
          <Link
            className="block text-link underline"
            to="/baselines#comparison"
          >
            Last gate · {gate.state}{" "}
            {gate.metrics
              .filter((r) => r.state === "failed")
              .map((r) => r.name)
              .join(", ")}
          </Link>
        )}
        {experiment && (
          <Link className="block text-link underline" to="/baselines#history">
            Last synthetic index comparison · {experiment.result.outcome}
          </Link>
        )}
      </div>
    </section>
  );
}
