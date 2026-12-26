import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { useResource } from "@/hooks/use-resource";
import { getTraces } from "@/lib/traces-api";
import { Button } from "@/components/ui/button";
import { readSetting, saveSetting } from "@/lib/workspace";
import { getDatabaseStatus } from "@/lib/database-api";
import { request } from "@/lib/sandbox-api";
import { library } from "@/lib/imported";
import { read, warning, clearWorkspace } from "@/lib/vault";
import type { Targets } from "./collections";
import type { SavedProfile } from "./connections";

const paths = [
  {
    name: "Database only",
    requires: "PostgreSQL 12+ · no code changes",
    setup:
      "Create a dedicated read-only login with schema USAGE and table SELECT. Enter the test host, schema, credentials and trusted CA. Inspect the IP before saving.",
    example: "pg_isready -h db.example.test -p 5432 -d sample_development",
    verify:
      "Check reachability from the server network, then connect and inspect a table. If verification fails, check role memberships, grants and the TLS hostname.",
    to: "/database",
    next: "Inspect PostgreSQL",
  },
  {
    name: "API only",
    requires: "Authorized test service · no code changes",
    setup:
      "Start the included fixture from the repository root or use your own development server. Inspect its exact origin and confirm the IP. Import OpenAPI or Postman, or enter a URL manually.",
    example:
      "docker compose --profile api-demo up -d api-fixture\n# In Docker, inspect http://independent-api:9090\n# Then preview http://independent-api:9090/openapi.json",
    verify:
      "Preview a GET, run a small sample and check response codes. If DNS changes, verify the service before revoking and approving again. Calls reach the real application.",
    to: "/collections",
    next: "Set up an API",
  },
  {
    name: "Full instrumentation",
    requires: "FastAPI + SQLAlchemy · code changes",
    setup:
      "Use the repository backend module in your application process. Add middleware before startup, attach your PostgreSQL engine before checkout and detach after draining requests.",
    example:
      "from app.instrumentation import Instrumentation, MemoryCollector, TraceMiddleware\ncollector = MemoryCollector(capacity=100)\ntracing = Instrumentation(collector, max_active=100, max_queries=100)\napp.add_middleware(TraceMiddleware, instrumentation=tracing)\ntracing.attach(engine)\n# After a request, inspect collector.snapshot() locally.\n# On shutdown call tracing.detach(engine).",
    verify:
      "Call a route that queries the attached engine. Check the local collector for SQL. If empty, check the middleware and engine instance. This dashboard only sees its own process. See docs/RUNTIME.md for the lifespan example.",
    to: "/traces",
    next: "Try the instrumented demo",
  },
];
const card =
  "rounded-lg border bg-card p-5 space-y-3 text-sm min-w-0 [overflow-wrap:anywhere]";
export function Guide() {
  const [index, setIndex] = useState(() =>
    Number(readSetting("guide", /^(0|1|2)$/, "0")),
  );
  const [hidden, setHidden] = useState(() => !!readSetting("skip", /^1$/));
  const [copy, setCopy] = useState("");
  const path = paths[index];
  function toggle() {
    saveSetting("skip", hidden ? "" : "1");
    setHidden(!hidden);
  }
  return (
    <div className="mt-6 space-y-4">
      <section className={card}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">Connect your application</h2>
          <Button size="sm" variant="ghost" onClick={toggle}>
            {hidden ? "Resume setup" : "Skip setup"}
          </Button>
        </div>
        {!hidden && (
          <>
            <div className="grid gap-2 md:grid-cols-3">
              {paths.map((p, i) => (
                <button
                  className={
                    "rounded-md border p-3 text-left hover:border-primary " +
                    (index === i ? "border-primary bg-accent" : "")
                  }
                  key={p.name}
                  aria-pressed={index === i}
                  onClick={() => {
                    saveSetting("guide", String(i));
                    setIndex(i);
                    setCopy("");
                  }}
                >
                  <strong>{p.name}</strong>
                  <span className="mt-1 block text-xs text-muted-foreground">
                    {p.requires}
                  </span>
                </button>
              ))}
            </div>
            <p>{path.setup}</p>
            <div className="flex items-start gap-2 rounded-md border bg-background p-3">
              <pre className="flex-1 whitespace-pre-wrap text-xs leading-5 [overflow-wrap:anywhere]">
                {path.example}
              </pre>
              <Button
                variant="outline"
                size="sm"
                onClick={async () => {
                  try {
                    await navigator.clipboard.writeText(path.example);
                    setCopy("Copied");
                  } catch {
                    setCopy("Select text to copy");
                  }
                }}
              >
                {copy || "Copy"}
              </Button>
            </div>
            <p className="text-muted-foreground">{path.verify}</p>
            <a
              className="block text-link underline"
              href={`https://github.com/panda-510/QueryFlight/blob/develop/docs/${["DATABASE_INTEGRATION", "API_IMPORT", "RUNTIME"][index]}.md`}
              target="_blank"
              rel="noreferrer"
            >
              {path.name} integration guide ↗
            </a>
            <Button asChild>
              <Link to={path.to}>{path.next} →</Link>
            </Button>
          </>
        )}
        <div className="flex flex-wrap gap-4 border-t pt-3 text-link">
          <Link to="/database">Connect database</Link>
          <Link to="/collections">Import APIs</Link>
          <Link to="/benchmarks">Benchmark endpoint</Link>
          <Link to="/traces">Explore demo</Link>
        </div>
      </section>
    </div>
  );
}
const tips: Record<string, string[]> = {
  "/database": [
    "Inspect catalog metadata without reading records. Connect a restricted test profile first, then choose a table.",
    "/analyzer",
    "Check SQL against a schema",
  ],
  "/analyzer": [
    "Check SQL without execution. Paste a query or choose a demo example. Estimated plans require an eligible PostgreSQL context.",
    "/database",
    "Choose a database",
  ],
  "/collections": [
    "Prepare a workload from a trusted specification. Verify the test origin before fetching a URL or sending requests.",
    "/benchmarks",
    "Set up a manual request",
  ],
  "/benchmarks": [
    "Measure a single endpoint on an approved test service. Start small, review failures, then save a reference.",
    "/collections",
    "Authorize or import an endpoint",
  ],
  "/lab": [
    "Create an isolated schema copy before testing changes. Choose the demo or a connected test database and generate synthetic rows.",
    "/database",
    "Prepare an external source",
  ],
  "/scale-lab": [
    "Measure growth with synthetic rows in a disposable sandbox. Generation replaces sandbox data and leaves source records untouched.",
    "/lab",
    "Prepare the sandbox",
  ],
  "/experiments": [
    "Compare a candidate index with the original plan on identical synthetic rows. Prepare a populated sandbox first.",
    "/lab",
    "Prepare a dataset",
  ],
  "/traces": [
    "Find repeated SQL within a request. Capture requires in-process instrumentation. Run the demo here or check setup.",
    "/",
    "View instrumentation steps",
  ],
  "/baselines": [
    "Save a reference snapshot and compare a compatible run. Label both measurements, then set limits and evaluate the regression budget.",
    "/benchmarks",
    "Measure an endpoint",
  ],
};
export function Guidance() {
  const { pathname } = useLocation();
  const tip = tips[pathname];
  return tip ? (
    <div className="mb-6 border-l-2 border-primary pl-3 text-sm leading-6 text-muted-foreground">
      {tip[0]}{" "}
      <Link className="text-link underline" to={tip[1]}>
        {tip[2]} →
      </Link>
    </div>
  ) : null;
}
const getOrigins = (signal: AbortSignal) =>
  request<Targets>("/api/setup/targets", { signal });
const getRecent = (signal: AbortSignal) =>
  getTraces(new URLSearchParams({ limit: "1" }), signal);
export function useSetupStatus() {
  const database = useResource(getDatabaseStatus);
  const api = useResource(getOrigins);
  const local = useResource(getRecent);
  const profile = database.resource;
  const db =
    profile.status === "loading"
      ? "Checking profile…"
      : profile.status === "error"
        ? "Status unavailable. Retry from Database."
        : (profile.data.profile || "No profile selected") +
          " · " +
          (profile.data.connected ? "Connected at last check" : "Disconnected");
  const trace =
    local.resource.status === "loading"
      ? "Checking demo capture…"
      : local.resource.status === "error"
        ? "Trace status unavailable"
        : local.resource.data.items.length
          ? "Local request captured"
          : "No local requests captured yet";
  const origins =
    api.resource.status === "success" ? api.resource.data : undefined;
  return {
    db,
    origins,
    trace,
    error: api.resource.status === "error",
    connected: profile.status === "success" && profile.data.connected,
    captured:
      local.resource.status === "success" &&
      local.resource.data.items.length > 0,
    loading: [profile, api.resource, local.resource].some(
      (r) => r.status === "loading",
    ),
    unavailable: [profile, api.resource, local.resource].some(
      (r) => r.status === "error",
    ),
    reload() {
      database.reload();
      api.reload();
      local.reload();
    },
  };
}
export function Hub() {
  const { db, trace, origins, error } = useSetupStatus();
  return (
    <div className="space-y-5">
      <h1 className="text-3xl font-semibold">Connections</h1>
      <p className="text-sm text-muted-foreground">
        Review local setup before choosing a workload. Status reflects the last
        page load. Saved details alone never establish a connection.
      </p>
      <div className="grid gap-4 md:grid-cols-2">
        <section className={card}>
          <h2 className="text-lg font-semibold">PostgreSQL</h2>
          <p>{db}</p>
          {read<SavedProfile[]>("profiles", []).map((p) => (
            <p key={p.name}>
              {p.name} · Verified {new Date(p.verified).toLocaleString()}
            </p>
          ))}
          <Link className="block text-link" to="/database">
            Connect or manage profiles →
          </Link>
        </section>
        <section className={card}>
          <h2 className="text-lg font-semibold">API origins</h2>
          {origins ? (
            Object.entries(origins.targets).length ? (
              Object.entries(origins.targets).map(([name, ip]) => (
                <p key={name}>
                  {name} → {ip} ·{" "}
                  {origins.stale?.includes(name)
                    ? "Expired"
                    : origins.saved?.[name]
                      ? "Approved " +
                        new Date(origins.saved[name]).toLocaleString()
                      : "Session only"}
                </p>
              ))
            ) : (
              <p>No browser approvals saved.</p>
            )
          ) : (
            <p>
              {error
                ? "Status unavailable. Retry in API Collections."
                : "Checking approvals…"}
            </p>
          )}
          <p>DNS and policy are checked again on use.</p>
          <Link className="block text-link" to="/benchmarks">
            Configure an API benchmark →
          </Link>
          <Link className="block text-link" to="/collections">
            Inspect or revoke an origin →
          </Link>
        </section>
        <section className={card}>
          <h2 className="text-lg font-semibold">Imported APIs</h2>
          {library.collections.length ? (
            library.collections.map((c, i) => (
              <p key={i}>
                {c.title} · {c.items.length}{" "}
                {c.items.length === 1 ? "operation" : "operations"}
              </p>
            ))
          ) : (
            <p>No templates saved in this browser.</p>
          )}
          <Link className="block text-link" to="/collections">
            Import or manage collections →
          </Link>
        </section>
        <section className={card}>
          <h2 className="text-lg font-semibold">Instrumentation</h2>
          <p>{trace}. Other processes cannot be verified here.</p>
          <Link className="block text-link" to="/traces">
            Run a demo request →
          </Link>
        </section>
      </div>
    </div>
  );
}
export function Settings() {
  return (
    <div className="space-y-5">
      <h1 className="text-3xl font-semibold">Settings</h1>
      <section className={card}>
        <h2 className="text-lg font-semibold">Documentation and setup</h2>
        <p>
          Use the header to switch theme. Revisit the setup guide to choose an
          integration or inspect the local API contract.
        </p>
        <Link className="text-link" to="/">
          Revisit setup
        </Link>{" "}
        ·{" "}
        <a className="text-link" href="/docs">
          Local API reference
        </a>
      </section>
      <section className={card}>
        <h2 className="text-lg font-semibold">Browser workspace</h2>
        <p>
          Export results first and close other tabs. Clearing removes this
          site’s saved templates, connection details, history, comparisons and
          preferences. Server profiles and origin approvals are separate.
        </p>
        <Link className="block text-link" to="/connections">
          Manage server connections →
        </Link>
        <Button
          variant="outline"
          onClick={() => {
            if (
              window.confirm(
                "Clear this browser workspace? This cannot be undone.",
              )
            )
              void clearWorkspace();
          }}
        >
          Clear browser workspace
        </Button>
      </section>
    </div>
  );
}
export function StorageNotice() {
  const [message, setMessage] = useState(warning);
  useEffect(() => {
    const update = () => setMessage(warning);
    window.addEventListener("workspace-error", update);
    return () => window.removeEventListener("workspace-error", update);
  }, []);
  return message ? (
    <p role="alert" className="mb-3 text-sm text-destructive">
      {message}
    </p>
  ) : null;
}
