import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  drafts,
  readSetting,
  saveSetting,
  useUnloadWarning,
} from "@/lib/workspace";
import { library } from "@/lib/imported";
import { Activity, Download, Play, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { request } from "@/lib/sandbox-api";

type Latency = {
  min: number;
  mean: number;
  max: number;
  p50: number;
  p90: number;
  p95: number;
  p99: number;
};
type Window = {
  second: number;
  duration: number;
  rps: number;
  success_rps: number;
  failed_rps: number;
  peak: number;
  count: number;
  latency_ms: Latency | null;
};
type Counts = {
  scheduled: number;
  goodput: number | null;
  failed_rps: number | null;
  successful_latency_ms: Latency | null;
  failed_latency_ms: Latency | null;
  rate_limited: number;
  retry_after_responses: number;
  approximate_percentiles: boolean;
  started: number;
  never_started: number;
  completed: number;
  successful: number;
  failed: number;
  timeouts: number;
  network_errors: number;
  cancelled: number;
  in_flight: number;
  peak: number;
  rps: number | null;
  error_rate: number | null;
  elapsed: number;
  bytes_received: number;
  latency_ms: Latency | null;
  series: Window[];
  statuses: Record<string, number>;
  errors: Record<string, number>;
  small_sample: boolean;
};
type Plan = {
  id: string;
  origin: string;
  method: string;
  requests: number;
  concurrency: number;
  seconds: number;
  warmup: number;
  confirmation_required: boolean;
};
export type Report = {
  plan: Omit<Plan, "id" | "origin"> & { endpoint_id: string };
  id: string;
  state: string;
  reason?: string;
  measured: Counts;
  warmup: Counts;
  elapsed: number;
  methodology: string;
  limitations: string;
};
const base = "/api/benchmarks";
const post = <T,>(path: string, body: unknown) =>
  request<T>(base + path, {
    method: "POST",
    headers: { "X-QueryFlight": "1" },
    body: JSON.stringify(body),
  });
const panel = "min-w-0 rounded-lg border bg-card p-5 space-y-4";
const input =
  "mt-1.5 block w-full min-w-0 rounded-md border bg-background px-3 py-2 font-normal";
const number = (n?: number | null) => (n == null ? "—" : n.toFixed(2));
const entries = (d: Record<string, number>) =>
  Object.entries(d)
    .map(([k, v]) => k + " × " + v)
    .join(" · ") || "None";
function object(source: string) {
  try {
    const value = JSON.parse(source.trim() || "{}");
    if (
      value &&
      typeof value === "object" &&
      !Array.isArray(value) &&
      Object.values(value).every((v) => typeof v === "string")
    )
      return value;
  } catch {
    /* Do not echo malformed private input. */
  }
  throw new Error(
    "Use JSON objects with string values for parameters and headers.",
  );
}
function Timeline({ rows }: { rows: Window[] }) {
  const [metric, setMetric] = useState<
    "rps" | "success_rps" | "failed_rps" | "peak" | "p50"
  >("rps");
  const values = rows.map((w) =>
    metric === "p50" ? w.latency_ms?.p50 : w[metric],
  );
  const max = Math.max(0, ...values.map((v) => v ?? 0));
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold">Measured intervals</h3>
        <select
          className="rounded-md border bg-background p-2"
          aria-label="Chart metric"
          value={metric}
          onChange={(e) => setMetric(e.target.value as typeof metric)}
        >
          <option value="rps">Completed / s</option>
          <option value="success_rps">Successful / s</option>
          <option value="failed_rps">Failed / s</option>
          <option value="peak">Peak in flight</option>
          <option value="p50">p50 latency (ms)</option>
        </select>
      </div>
      <div className="text-xs text-muted-foreground">
        Maximum {number(max)} · zero baseline · latest 120 one-second windows,
        last may be partial
      </div>
      <div
        className="flex h-32 items-end overflow-hidden border-b bg-muted/40"
        aria-hidden="true"
      >
        {values.map((v, i) => (
          <div
            key={i}
            className="min-w-0 bg-primary odd:bg-primary/80"
            title={rows[i].second + "s · " + number(v)}
            style={{
              flex: rows[i].duration + " 1 0%",
              height: ((v ?? 0) / (max || 1)) * 100 + "%",
            }}
          />
        ))}
      </div>
      <div className="flex justify-between text-xs text-muted-foreground">
        <span>{rows[0].second} s</span>
        <span>{number(rows.at(-1)!.second + rows.at(-1)!.duration)} s</span>
      </div>
      <details>
        <summary className="cursor-pointer font-medium">Interval data</summary>
        <div className="max-h-72 overflow-auto">
          <table className="w-full whitespace-nowrap text-left tabular-nums">
            <thead>
              <tr>
                {[
                  "Start (s)",
                  "Window (s)",
                  "Done/s",
                  "OK/s",
                  "Failed/s",
                  "Peak",
                  "p50 ms",
                  "p95 ms",
                  "Samples",
                ].map((h) => (
                  <th className="p-2" key={h}>
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((w) => (
                <tr className="border-t [&>td]:p-2" key={w.second}>
                  <td>{w.second}</td>
                  <td>{w.duration.toFixed(4)}</td>
                  <td>{number(w.rps)}</td>
                  <td>{number(w.success_rps)}</td>
                  <td>{number(w.failed_rps)}</td>
                  <td>{w.peak}</td>
                  <td>{number(w.latency_ms?.p50)}</td>
                  <td>{number(w.latency_ms?.p95)}</td>
                  <td>{w.count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}
function Results({ report: r }: { report: Report }) {
  const m = r.measured;
  const l = m.latency_ms;
  const serverErrors = Object.entries(m.statuses).reduce(
    (count, [status, n]) => count + (status.startsWith("5") ? n : 0),
    0,
  );
  return (
    <section className={panel}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">HTTP measurements</h2>
        <Button asChild variant="outline">
          <a href={base + "/" + r.id + "/export"} download>
            <Download />
            Export JSON
          </a>
        </Button>
      </div>
      <dl className="grid grid-cols-2 gap-4 border-y py-4 tabular-nums sm:grid-cols-4">
        {Object.entries({
          "Total req/s": number(m.rps),
          "Goodput · successful/s": number(m.goodput),
          "Failed / s": number(m.failed_rps),
          "HTTP 429": m.rate_limited,
          Configured: m.scheduled,
          Started: m.started,
          Completed: m.completed,
          Remaining: m.scheduled - m.completed - m.cancelled,
          "Success rate":
            m.error_rate == null ? "—" : number(100 * (1 - m.error_rate)) + "%",
          "Error rate":
            m.error_rate == null ? "—" : number(m.error_rate * 100) + "%",
          Successful: m.successful,
          Failed: m.failed,
          "In flight": m.in_flight,
          "Peak in flight": m.peak,
        }).map(([k, v]) => (
          <div key={k}>
            <dt className="text-xs text-muted-foreground">{k}</dt>
            <dd className="mt-1 text-xl font-semibold">{v}</dd>
          </div>
        ))}
      </dl>
      <p>
        Started {m.started} · never started {m.never_started} · cancelled{" "}
        {m.cancelled} · measured {number(m.elapsed)} s
      </p>
      <p>
        Warm-up · {r.warmup.completed} completed · {r.warmup.failed} failed ·{" "}
        {r.warmup.cancelled} cancelled
      </p>
      {m.rate_limited > 0 && (
        <div
          role="status"
          className="rounded-md border border-warning p-3 text-warning"
        >
          <strong>
            {m.rate_limited >= Math.max(1, m.completed * 0.05)
              ? "High rate limiting"
              : "Rate limiting detected"}
          </strong>{" "}
          · {m.rate_limited} HTTP 429 responses. Retry-After present on{" "}
          {m.retry_after_responses}. Rejections count as failures. No automatic
          retries. Cancel and check the service quota before another run.
        </div>
      )}
      {m.completed > 0 && (
        <div className="space-y-2 text-sm leading-6">
          {serverErrors > 0 && (
            <p>
              <strong>{serverErrors} HTTP 5xx responses.</strong> A server or
              gateway reported an error. Check matching service logs and
              expected status codes before increasing load.
            </p>
          )}
          {m.network_errors > 0 && (
            <p>
              <strong>{m.network_errors} network errors.</strong> Verify
              reachability from the QueryFlight process, TLS trust and
              connection limits before repeating the test.
            </p>
          )}
          {m.timeouts > 0 && (
            <p>
              <strong>{m.timeouts} timeouts.</strong> The client deadline
              expired. Compare client and server timing. Verify write effects
              before repeating a call.
            </p>
          )}
          {m.failed > 0 && (
            <p>
              <strong>
                {number(m.goodput)} successful/s out of {number(m.rps)}{" "}
                completed/s.
              </strong>{" "}
              Failures reduce useful throughput. Check the status and error
              breakdown before interpreting latency.
            </p>
          )}
          {l && m.completed >= 100 && l.p50 > 0 && l.p95 >= 2 * l.p50 && (
            <p>
              <strong>Wide latency spread.</strong>{" "}
              {m.approximate_percentiles ? "Approximate " : ""}p95 was{" "}
              {number(l.p95)} ms, at least twice the median of {number(l.p50)}{" "}
              ms. Compare successful and failed calls separately against a
              matching baseline. This is a relative signal, not a budget
              verdict.
            </p>
          )}
        </div>
      )}
      <h3 className="font-semibold">Latency (ms) · all completed requests</h3>
      {m.approximate_percentiles && (
        <p className="text-muted-foreground">
          Approximate percentiles · logarithmic bins with 2% spacing. Min, mean
          and max use observed times.
        </p>
      )}
      {l ? (
        <dl className="grid grid-cols-3 gap-3 rounded-md bg-muted p-4 tabular-nums sm:grid-cols-7">
          {(["min", "mean", "p50", "p90", "p95", "p99", "max"] as const).map(
            (k) => (
              <div key={k}>
                <dt className="text-xs text-muted-foreground">{k}</dt>
                <dd className="font-semibold">{l[k].toFixed(3)}</dd>
              </div>
            ),
          )}
        </dl>
      ) : (
        <p>No completed samples yet.</p>
      )}
      <div className="grid gap-3 sm:grid-cols-2">
        {(
          [
            ["Successful", m.successful_latency_ms],
            ["Failed", m.failed_latency_ms],
          ] as const
        ).map(([title, stats]) => (
          <div key={title} className="rounded-md border p-3">
            <h4 className="mb-2 font-medium">{title} latency (ms)</h4>
            {stats ? (
              <div className="flex flex-wrap gap-x-4 gap-y-1 font-mono text-xs">
                {(
                  ["min", "mean", "p50", "p90", "p95", "p99", "max"] as const
                ).map((k) => (
                  <span key={k}>
                    {k} {stats[k].toFixed(3)}
                  </span>
                ))}
              </div>
            ) : (
              <p className="text-muted-foreground">No samples</p>
            )}
          </div>
        ))}
      </div>
      {m.small_sample && (
        <p className="text-warning">
          Fewer than 100 samples. Interpret p95 and p99 cautiously.
        </p>
      )}
      {m.series.length > 0 && <Timeline rows={m.series} />}
      <p>HTTP status · {entries(m.statuses)}</p>
      <p>Errors · {entries(m.errors)}</p>
      <p>
        Timeouts {m.timeouts} · network errors {m.network_errors} ·{" "}
        {m.bytes_received} body bytes observed
      </p>
      <p className="text-xs leading-5 text-muted-foreground">
        {r.methodology} {r.limitations}
      </p>
    </section>
  );
}
const defaults = {
  id: "manual",
  name: "Manual endpoint",
  method: "GET",
  url: "",
  environment: "local",
  path: "",
  query: "",
  headers: "",
  kind: "none",
  key: "",
  username: "",
  value: "",
  body: "",
  content_type: "application/json",
  requests: "100",
  concurrency: "5",
  timeout: "5",
  seconds: "60",
  warmup: "0",
  rate: "",
  expected: "200",
};
const workloadFields = [
  "requests",
  "concurrency",
  "warmup",
  "timeout",
  "seconds",
  "rate",
] as const;
const numeric = /^\d{1,7}(?:\.\d{1,5})?$/;
function workload(form?: typeof defaults) {
  const values = { ...defaults };
  for (const key of workloadFields) {
    values[key] = form ? form[key] : readSetting(key, numeric, defaults[key]);
  }
  return values;
}
import { read, save } from "@/lib/vault";
async function rememberRun(job: Report) {
  if (job.state !== "completed") return;
  const history = read<Report[]>("runs", []);
  if (!history.some((r) => r.id === job.id))
    await save("runs", [job, ...history].slice(0, 10));
}
const presets = [
  ["Quick test", 100, 2, 10, 60],
  ["Light load", 1000, 4, 25, 120],
  ["Moderate load", 10000, 6, 50, 600],
  ["Heavy load", 100000, 8, 100, 3600],
  ["Large-scale test", 1000000, 10, 200, 14400],
  ["Single request", 1, 1, 1, 60],
] as const;
const uuid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
function duration(seconds: number) {
  if (!Number.isFinite(seconds)) return "—";
  const n = Math.ceil(seconds);
  return n < 60 ? n + " s" : Math.floor(n / 60) + " min " + (n % 60) + " s";
}
export function ApiBenchmark() {
  const [form, setForm] = useState(() => {
    const pending = library.pending;
    if (!pending)
      return {
        ...workload(),
        ...drafts.endpoint,
        ...read("requestDefaults", {}),
      };
    const { op, base, id } = pending;
    return {
      ...workload(),
      id,
      name: op.name,
      method: op.method,
      url: base + op.path,
      kind: op.kind,
      key: op.key,
      expected: op.expected,
      content_type: op.content_type,
      body: op.body,
      path: JSON.stringify(op.params),
      query: JSON.stringify(op.query),
      headers: JSON.stringify(op.headers),
    };
  });
  useEffect(() => {
    library.pending = undefined;
  }, []);
  useEffect(() => {
    const { id, name, url, method, kind, environment, content_type, expected } =
      form;
    drafts.endpoint = {
      id,
      name,
      url,
      method,
      kind,
      environment,
      content_type,
      expected,
    };
    void save("requestDefaults", {
      method,
      environment,
      content_type,
      kind,
      expected: /^\d{3}(, *\d{3})*$/.test(expected) ? expected : "200",
    });
    for (const key of workloadFields)
      saveSetting(key, numeric.test(form[key]) ? form[key] : "");
  }, [form]);
  useUnloadWarning(
    !!(form.value || form.body || form.headers || form.query || form.username),
  );
  const [previous, setPrevious] = useState(() => readSetting("run", uuid));
  const unresolved = [
    ...new Set(
      [
        form.url,
        form.path,
        form.headers,
        form.query,
        form.body.replaceAll("{{qf:sequence}}", ""),
      ].flatMap((v) => v.match(/\{\{[^{}]+\}\}/g) ?? []),
    ),
  ];
  const [plan, setPlan] = useState<Plan>();
  const [job, setJob] = useState<Report>();
  const [error, setError] = useState("");
  const [watch] = useState(() => readSetting("watch", uuid));
  const [busy, setBusy] = useState(watch ? "Checking live status" : "");
  const total = Number(form.requests) + Number(form.warmup);
  const minimum =
    Number(form.rate) > 0 ? Math.max(0, total - 1) / Number(form.rate) : null;
  const [preset, setPreset] = useState(() => readSetting("preset", /^[0-5]$/));
  useEffect(() => {
    saveSetting("preset", preset);
  }, [preset]);
  useEffect(() => {
    if (!watch) return;
    const controller = new AbortController();
    const { signal } = controller;
    request<Report>(base + "/" + watch, {
      signal: AbortSignal.any([signal, AbortSignal.timeout(8000)]),
    })
      .then(async (data) => {
        if (signal.aborted) return;
        if (data.id !== watch || !data.plan) throw Error("Result unavailable.");
        await rememberRun(data);
        if (signal.aborted) return;
        setPlan({ ...data.plan, id: data.id, origin: "" });
        setJob(data);
      })
      .catch((e) => {
        if (signal.aborted) return;
        if (e.message.includes("unavailable")) {
          saveSetting("watch", "");
          saveSetting("run", "");
          setPrevious("");
        }
        setError(e.message);
      })
      .finally(() => {
        if (!signal.aborted) setBusy("");
      });
    return () => controller.abort();
  }, [watch]);
  const [confirm, setConfirm] = useState(false);
  const active =
    !!job && !["completed", "cancelled", "failed"].includes(job.state);
  useEffect(() => {
    if (job && !active && readSetting("watch", uuid) === job.id)
      saveSetting("watch", "");
  }, [job, active]);
  const write = ["POST", "PUT", "PATCH", "DELETE"].includes(form.method);
  function bind(k: keyof typeof defaults) {
    return {
      value: form[k],
      onChange: (e: { target: { value: string } }) => {
        if (
          ["requests", "concurrency", "warmup", "seconds", "rate"].includes(k)
        )
          setPreset("");
        const clear =
          k === "url" && form.url !== e.target.value
            ? {
                path: "",
                query: "",
                headers: "",
                body: "",
                username: "",
                value: "",
              }
            : k === "kind"
              ? { username: "", value: "", key: "" }
              : {};
        setForm({ ...form, ...clear, [k]: e.target.value });
        setPlan(undefined);
        setConfirm(false);
        setError("");
      },
      className: input,
    };
  }
  useEffect(() => {
    if (!active || !job || busy) return;
    const ctrl = new AbortController();
    const timer = setTimeout(
      () =>
        request<Report>(base + "/" + job.id, {
          signal: AbortSignal.any([ctrl.signal, AbortSignal.timeout(8000)]),
        })
          .then(async (next) => {
            await rememberRun(next);
            if (!ctrl.signal.aborted) {
              setJob(next);
              setError("");
            }
          })
          .catch((e) => {
            if (!ctrl.signal.aborted) {
              setError(e.message);
              if (e.message.includes("unavailable")) {
                setJob(undefined);
                setPlan(undefined);
                setPrevious("");
                saveSetting("run", "");
                saveSetting("watch", "");
              } else setJob({ ...job });
            }
          }),
      error ? 1600 : job.plan.requests > 10000 ? 1000 : 350,
    );
    return () => {
      clearTimeout(timer);
      ctrl.abort();
    };
  }, [active, job, busy, error]);
  async function resume() {
    if (busy || !previous) return;
    setBusy("Checking retained result");
    setError("");
    try {
      const data = await request<Report>(base + "/" + previous);
      if (data.id !== previous || !data.plan)
        throw Error("Result unavailable.");
      setPlan({ ...data.plan, id: data.id, origin: "" });
      await rememberRun(data);
      setJob(data);
      setConfirm(false);
    } catch (cause) {
      const message =
        cause instanceof Error ? cause.message : "Could not load this run.";
      if (message.includes("unavailable")) {
        setPrevious("");
        saveSetting("run", "");
      }
      setError(message);
    } finally {
      setBusy("");
    }
  }
  async function action(mode: "Checking" | "Starting" | "Cancelling") {
    if (busy) return;
    setError("");
    setBusy(mode);
    try {
      if (mode === "Checking") {
        setPlan(undefined);
        setConfirm(false);
        if (
          !Number.isInteger(Number(form.requests)) ||
          Number(form.requests) < 1 ||
          total > 1000000
        )
          throw Error(
            "Request count must be a positive whole number. Maximum 1,000,000 including warm-ups.",
          );
        if (
          !Number.isInteger(Number(form.concurrency)) ||
          Number(form.concurrency) < 1 ||
          Number(form.concurrency) > 50
        )
          throw Error("Concurrency must be a whole number from 1 to 50.");
        const codes = form.expected.split(",").map((value) => value.trim());
        if (
          codes.length > 32 ||
          new Set(codes).size !== codes.length ||
          !codes.every((value) => /^[2-5]\d{2}$/.test(value))
        )
          throw Error(
            "Use up to 32 unique HTTP status codes from 200 to 599, separated by commas.",
          );
        const {
          id,
          name,
          method,
          url,
          kind,
          key,
          username,
          value,
          content_type,
          environment,
        } = form;
        const endpoint = {
          version: "qf-endpoint-1",
          id,
          name,
          method,
          url,
          path: object(form.path),
          query: object(form.query),
          headers: object(form.headers),
          auth:
            kind === "none"
              ? { kind }
              : {
                  kind,
                  value,
                  username: kind === "basic" ? username : "",
                  key: ["header", "query"].includes(kind) ? key : undefined,
                },
          body: write ? form.body : "",
          content_type,
          timeout: Number(form.timeout),
          expected: codes.map(Number),
        };
        setPlan(
          await post<Plan>("/preview", {
            endpoint,
            environment,
            requests: Number(form.requests),
            concurrency: Number(form.concurrency),
            seconds: Number(form.seconds),
            warmup: Number(form.warmup),
            rate: form.rate ? Number(form.rate) : null,
          }),
        );
      } else if (plan) {
        const start = mode === "Starting";
        if (start) {
          saveSetting("watch", plan.id);
          saveSetting("run", plan.id);
          setPrevious(plan.id);
        }
        const result = await post<Report>(
          "/" + plan.id + (start ? "/start" : "/cancel"),
          start ? { confirm } : {},
        );
        await rememberRun(result);
        setJob(result);
        if (start) {
          setForm({
            ...workload(form),
            id: form.id,
            name: form.name,
            method: form.method,
          });
        }
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }
  return (
    <div className="min-w-0 space-y-5 text-sm [overflow-wrap:anywhere]">
      <header>
        <p className="mb-2 text-xs font-semibold uppercase tracking-widest text-muted-foreground">
          API-only mode
        </p>
        <h1 className="text-3xl font-semibold tracking-tight">API Benchmark</h1>
        <p className="mt-3 flex items-center gap-2 text-sm leading-6 text-muted-foreground">
          <Activity size={18} className="shrink-0" />
          HTTP only · No SQL attribution. The target uses its own database. Even
          GET requests may have side effects.
        </p>
      </header>
      {!job && previous && !plan && (
        <Button variant="outline" disabled={!!busy} onClick={resume}>
          Check last benchmark
        </Button>
      )}
      {!job && (
        <fieldset disabled={!!busy} className="min-w-0 space-y-5">
          <section className={panel}>
            <h2 className="text-lg font-semibold">Endpoint</h2>
            <p className="text-muted-foreground">
              Workload limits resume in this browser. Re-enter private inputs
              after navigation. Validate the endpoint before each run.
            </p>
            <div className="grid gap-3 sm:grid-cols-3">
              <label>
                Display name
                <input {...bind("name")} autoComplete="off" />
              </label>
              <label>
                Public endpoint ID
                <input {...bind("id")} autoComplete="off" />
              </label>
              <label>
                Environment
                <select {...bind("environment")}>
                  <option>local</option>
                  <option>development</option>
                  <option>test</option>
                </select>
              </label>
            </div>
            <div className="grid gap-3 sm:grid-cols-[8rem_1fr]">
              <label>
                Method
                <select {...bind("method")}>
                  {[
                    "GET",
                    "HEAD",
                    "OPTIONS",
                    "POST",
                    "PUT",
                    "PATCH",
                    "DELETE",
                  ].map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
              </label>
              <label>
                Endpoint URL
                <input
                  {...bind("url")}
                  autoComplete="off"
                  spellCheck={false}
                  placeholder="http://api-fixture:9090/ok"
                />
              </label>
            </div>
            <p className="text-xs leading-5 text-muted-foreground">
              <Link to="/collections" className="underline">
                Authorize your origin in API Collections
              </Link>
              . Editing the URL clears private fields. In Docker, localhost
              means the container. Use host.docker.internal for an authorized
              host application.
            </p>
            {write && (
              <p className="text-warning">
                This method can change target data. Cancellation cannot undo
                writes.
              </p>
            )}
            <div className="grid gap-3 md:grid-cols-3">
              {(["path", "query", "headers"] as const).map((k) => (
                <label key={k}>
                  {
                    {
                      path: "Path parameters",
                      query: "Query parameters",
                      headers: "Custom headers",
                    }[k]
                  }
                  <textarea
                    {...bind(k)}
                    rows={2}
                    autoComplete="off"
                    spellCheck={false}
                    placeholder={'{"key":"value"}'}
                  />
                </label>
              ))}
            </div>
            <div className="grid gap-3 sm:grid-cols-3">
              <label>
                Authentication
                <select {...bind("kind")}>
                  <option value="none">None</option>
                  <option value="bearer">Bearer token</option>
                  <option value="basic">Basic</option>
                  <option value="header">API key header</option>
                  <option value="query">API key query</option>
                </select>
              </label>
              {form.kind === "basic" && (
                <label>
                  Username
                  <input autoComplete="off" {...bind("username")} />
                </label>
              )}
              {["header", "query"].includes(form.kind) && (
                <label>
                  Key name
                  <input {...bind("key")} />
                </label>
              )}
              {form.kind !== "none" && (
                <label>
                  Runtime secret
                  <input
                    {...bind("value")}
                    type="password"
                    autoComplete="new-password"
                  />
                </label>
              )}
            </div>
            {form.kind === "query" && (
              <p className="text-warning">
                Query keys may appear in the target’s access logs. Prefer a
                header when supported.
              </p>
            )}
            {write && (
              <>
                <label className="block">
                  Content type
                  <select {...bind("content_type")}>
                    <option>application/json</option>
                    <option>text/plain</option>
                    <option>application/x-www-form-urlencoded</option>
                  </select>
                </label>
                <label className="block">
                  Request body
                  <textarea
                    {...bind("body")}
                    rows={3}
                    autoComplete="off"
                    spellCheck={false}
                  />
                </label>
                <p className="break-words text-muted-foreground">
                  Use <code>{"{{qf:sequence}}"}</code> in text or a form value
                  such as <code>{"item={{qf:sequence}}"}</code>. JSON must be
                  valid before substitution. Use a quoted string such as{" "}
                  <code>{'{"item":"fixture-{{qf:sequence}}"}'}</code>. The
                  counter starts at 1 on each run and includes warm-ups.
                </p>
              </>
            )}
          </section>
          <section className={panel}>
            <h2 className="text-lg font-semibold">Workload</h2>
            <label className="block">
              Workload preset
              <select
                className={input}
                value={preset}
                onChange={(e) => {
                  const index = e.target.value;
                  setPreset(index);
                  if (index === "") return;
                  const [, requests, concurrency, rate, seconds] =
                    presets[Number(index)];
                  setForm({
                    ...form,
                    requests: String(requests),
                    concurrency: String(concurrency),
                    rate: String(rate),
                    seconds: String(seconds),
                    warmup: "0",
                  });
                  setPlan(undefined);
                  setConfirm(false);
                  setError("");
                }}
              >
                <option value="">Custom configuration</option>
                {presets.map(([label, n], i) => (
                  <option key={label} value={i}>
                    {label} · {n.toLocaleString("en-US")}{" "}
                    {n === 1 ? "request" : "requests"}
                  </option>
                ))}
              </select>
            </label>
            <p className="text-muted-foreground">
              Single request sends one real call after preview and start.
              Preview alone sends none. Requests sets the measured count.
              Concurrency limits simultaneous requests. The rate cap limits
              starts per second across all workers. Leave it blank only for an
              approved unpaced run.
            </p>
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
              {(
                [
                  ["requests", "Requests", 1, 1000000],
                  ["concurrency", "Concurrency", 1, 50],
                  ["warmup", "Warm-up requests", 0, 100],
                  ["timeout", "Request timeout (s)", 0.05, 30],
                  ["seconds", "Overall timeout (s)", 0.1, 14400],
                  ["rate", "Rate cap (req/s)", 0.1, 500],
                ] as const
              ).map(([k, title, min, max]) => (
                <label key={k}>
                  {title}
                  <input
                    type="number"
                    {...bind(k)}
                    min={min}
                    max={max}
                    step={
                      ["requests", "concurrency", "warmup"].includes(k)
                        ? 1
                        : "any"
                    }
                    placeholder="Unpaced"
                  />
                </label>
              ))}
            </div>
            <label className="block">
              Expected status codes
              <input {...bind("expected")} placeholder="200, 204" />
            </label>
            <p className="text-xs text-muted-foreground">
              Up to 1,000,000 including warm-ups · 50 concurrent · 4 h · 16 KiB
              request · 1 MiB response. Use only approved test applications.
            </p>
            {minimum !== null && total > 0 && (
              <p
                className={
                  minimum >= Number(form.seconds)
                    ? "text-warning"
                    : "text-muted-foreground"
                }
              >
                At least {duration(minimum)} to start all{" "}
                {total.toLocaleString("en-US")} requests at this cap. Responses
                may take longer.{" "}
                {minimum >= Number(form.seconds)
                  ? "The deadline will interrupt this workload. Increase it or reduce the count."
                  : ""}
              </p>
            )}
            {!form.url.trim() && (
              <p className="text-muted-foreground">
                Enter an endpoint URL to enable preview.
              </p>
            )}
            {unresolved.length > 0 && (
              <p role="status" className="text-warning">
                Replace unresolved variables in the fields above ·{" "}
                {unresolved.join(", ")}
              </p>
            )}
            <Button
              disabled={!form.url.trim() || !!busy || !!unresolved.length}
              onClick={() => action("Checking")}
            >
              <ShieldCheck />
              Validate and preview
            </Button>
          </section>
        </fieldset>
      )}
      {error && (
        <p role="alert" className="text-destructive">
          {error}
        </p>
      )}
      {busy && <p role="status">{busy}…</p>}
      {plan && (
        <section className={panel}>
          <h2 className="font-semibold text-success">
            {job ? "Benchmark result" : "Registered origin"} · {plan.method}{" "}
            {plan.origin}
          </h2>
          <p>
            {job?.plan?.endpoint_id ?? form.name} · {plan.requests} requests ·
            concurrency {plan.concurrency} · {plan.warmup} warm-up ·{" "}
            {plan.seconds} s limit
          </p>
          {!job ? (
            <>
              {plan.confirmation_required && (
                <label className="block">
                  <input
                    type="checkbox"
                    checked={confirm}
                    onChange={(e) => setConfirm(e.target.checked)}
                  />{" "}
                  I authorize{" "}
                  {(plan.requests + plan.warmup).toLocaleString("en-US")}{" "}
                  requests including warm-ups. This may exhaust quotas, overload
                  the service or change data. Cancellation cannot reverse
                  writes.
                </label>
              )}
              <Button
                disabled={!!busy || (plan.confirmation_required && !confirm)}
                onClick={() => action("Starting")}
              >
                <Play />
                Start benchmark
              </Button>
            </>
          ) : (
            <>
              <p role="status">
                Benchmark · {active && error ? "status unavailable" : job.state}{" "}
                · {number(job.elapsed)} s {job.reason}
              </p>
              <p className="tabular-nums text-muted-foreground">
                {job.measured.completed} / {plan.requests} measured ·{" "}
                {job.measured.in_flight} in flight · {job.measured.failed}{" "}
                failed
              </p>
              {active && !error && (
                <p className="text-muted-foreground">
                  Estimated time left ·{" "}
                  {job.measured.rps
                    ? duration(
                        (plan.requests - job.measured.completed) /
                          job.measured.rps,
                      )
                    : "Waiting for measurements"}
                  . You may leave this page. Restarting the server ends the run.
                </p>
              )}
              <progress
                className="w-full accent-primary"
                value={job.measured.completed}
                max={plan.requests}
                aria-label="Measured requests completed"
              />
              {active ? (
                <Button
                  variant="outline"
                  disabled={!!busy || job.state === "cancelling"}
                  onClick={() => action("Cancelling")}
                >
                  Cancel benchmark
                </Button>
              ) : (
                <Button
                  variant="outline"
                  onClick={() => {
                    setJob(undefined);
                    setPlan(undefined);
                    setConfirm(false);
                    setError("");
                  }}
                >
                  New benchmark
                </Button>
              )}
            </>
          )}
        </section>
      )}
      {job && <Results report={job} />}
      {job?.state === "completed" && (
        <div className="flex flex-wrap items-center gap-3">
          <p className="w-full">
            Check failures and goodput first. Compare only matching workloads
            and datasets.
          </p>
          <Button asChild>
            <Link to="/baselines#measurements" state={{ run: job.id }}>
              Compare in Baselines
            </Link>
          </Button>
          <Link
            className="text-link"
            to="/baselines#measurements"
            state={{ run: job.id }}
          >
            Save a baseline
          </Link>
          <Link className="text-link" to="/baselines#budget">
            Configure a regression budget
          </Link>
        </div>
      )}
    </div>
  );
}
