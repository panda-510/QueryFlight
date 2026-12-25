import { useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  ArrowUpRight,
  Box,
  Database,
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

      <section className="mt-6 space-y-3 rounded-lg border bg-card p-5">
        <h2 className="text-lg font-semibold">Connect your application</h2>
        <p className="text-sm text-muted-foreground">Inspect PostgreSQL or benchmark an API independently. Only supported instrumentation connects HTTP requests to SQL. API requests use the application’s own database.</p>
        <div className="flex flex-wrap gap-2">
          <Button asChild><Link to="/database">Connect database</Link></Button>
          <Button asChild variant="outline"><Link to="/collections">Import APIs</Link></Button>
          <Button asChild variant="outline"><Link to="/benchmarks">Benchmark endpoint</Link></Button>
          <Button asChild variant="ghost"><Link to="/traces">Explore demo</Link></Button>
        </div>
      </section>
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
          <section className="px-1" aria-labelledby="next-heading">
            <h2
              id="next-heading"
              className="text-xs font-semibold uppercase tracking-widest text-muted-foreground"
            >
              Suggested workflow
            </h2>
            <ol className="mt-5 space-y-5">
              {[
                ["01", "Explore the demo", "Run the seeded shop request"],
                ["02", "Trace a request", "Open Request Explorer"],
                ["03", "Find repeated SQL", "Compare lazy and eager loading"],
              ].map(([step, title, detail]) => (
                <li key={step} className="flex items-start gap-3">
                  <span className="flex size-7 shrink-0 items-center justify-center rounded-md border bg-card font-mono text-xs text-muted-foreground">
                    {step}
                  </span>
                  <div>
                    <p className="text-sm font-medium">{title}</p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {detail}
                    </p>
                  </div>
                </li>
              ))}
            </ol>
            <p className="mt-6 flex items-start gap-2 border-t pt-4 text-xs leading-5 text-muted-foreground">
              <ArrowRight
                size={14}
                className="mt-1 shrink-0"
                aria-hidden="true"
              />
              Compare equivalent results before drawing conclusions from timings.
            </p>
          </section>
        </aside>
      </div>
    </>
  );
}
