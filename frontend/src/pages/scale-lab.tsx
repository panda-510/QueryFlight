import { useEffect, useState } from "react";
import {save} from "@/lib/vault";
import { drafts } from "@/lib/workspace";
import { Link } from "react-router-dom";
import { EmptyState } from "@/components/empty-state";
import { Download, Play, ShieldCheck, ChartNoAxesCombined } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  getSandboxStatus,
  inspectSandbox,
  request,
  type SandboxDetail,
} from "@/lib/sandbox-api";

type Counts = Record<string, number>;
type Plan = {
  id: string;
  sandbox_id: string;
  replace: string | null;
  previous_counts: Counts;
  scales: {
    requested: number;
    counts: Counts;
    total: number;
    estimate: number;
  }[];
  total: number;
  peak: number;
  available: number;
  reserve: number;
  budget: number;
  cumulative_estimate: number;
  executions: number;
  limits: { seconds: number };
  environment: Record<string, string>;
  parameters: Record<string, string>;
  query: string;
  candidate?: { definition: string };
  suggestions: { definition: string; table: string; columns: string[] }[];
  warnings: string[];
  warmups: number;
  repetitions: number;
};
type Profile = {
  execution: number;
  planning: number;
  minimum: number;
  maximum: number;
  mad: number;
  rows: number;
  samples: number[];
  hits: number;
  reads: number;
  nodes: {
    kind: string;
    relation?: string;
    index?: string;
    depth: number;
    estimated: number;
    actual: number;
    loops: number;
  }[];
};
type Point = {
  requested: number;
  dataset: {
    actual: Counts;
    total: number;
    elapsed: number;
    database_bytes: number;
  };
  baseline: Profile;
  experimental?: Profile;
  speedup?: number | null;
  outcome: string;
  build_ms?: number;
  size_bytes?: number;
  equivalent?: boolean;
  cleanup: boolean;
  improvement?: number | null;
  change_ms?: number;
  plan_changed?: boolean;
};
type Report = {
  state: string;
  current: number | null;
  results: Point[];
  elapsed: number;
  error?: string;
  iteration?: number;
  generated?: number;
  cleanup?: boolean;
  plan: Plan;
};
const api = "/api/simulations";
const field = "mt-1 block w-full rounded-md border bg-background px-3 py-2";
const panel = "min-w-0 space-y-4 rounded-lg border bg-card p-5";
const fmt = (n: number) => n.toLocaleString("en-US");
const mib = (n: number) => (n / 1048576).toFixed(1) + " MiB";
const describe = (counts: Counts) =>
  Object.entries(counts)
    .map(([k, v]) => k + " " + fmt(v))
    .join(" · ");
const terminal = ["completed", "cancelled", "failed", "recovery required"];
function Trace({ p, title }: { p: Profile; title: string }) {
  return (
    <div className="min-w-0 space-y-2">
      <h4 className="font-semibold">
        {title} · {p.execution} ms
      </h4>
      <p>
        {p.samples.length} runs · {p.samples.join(" / ")} ms
      </p>
      <p>
        Range {p.minimum}–{p.maximum} ms · MAD {p.mad.toFixed(3)} ms
      </p>
      <p>
        Planning {p.planning} ms · {p.rows} output rows
      </p>
      <p>
        {p.hits} shared hits · {p.reads} reads
      </p>
      <ol className="divide-y rounded-md border bg-muted/40 px-3">
        {p.nodes.map((n, i) => (
          <li
            key={i}
            className="py-2"
            style={{ paddingLeft: Math.min(n.depth, 5) * 10 }}
          >
            <code>
              {n.kind} {n.relation} {n.index}
            </code>
            <p className="text-xs text-muted-foreground">
              {n.estimated} estimated · {n.actual} actual per loop · {n.loops}{" "}
              loops
            </p>
          </li>
        ))}
      </ol>
    </div>
  );
}
function Results({ report: r }: { report: Report }) {
  const [metric, setMetric] = useState("Median SQL (ms)");
  const [log, setLog] = useState(false);
  const indexed = !!r.plan.candidate;
  const metrics = [
    "Median SQL (ms)",
    "Shared hits",
    "Shared reads",
    ...(indexed ? ["Speedup (×)"] : []),
  ];
  function value(p: Profile) {
    return metric === metrics[0]
      ? p.execution
      : metric === metrics[1]
        ? p.hits
        : p.reads;
  }
  const bars = r.results.map((x) => ({
    x,
    values:
      metric === metrics[3]
        ? [x.speedup]
        : [
            value(x.baseline),
            ...(x.experimental ? [value(x.experimental)] : []),
          ],
  }));
  const scale = (v: number) => (log ? Math.log10(1 + v) : v);
  const max = Math.max(
    0,
    ...bars.flatMap((b) => b.values.map((v) => scale(v ?? 0))),
  );
  return (
    <section className={panel}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-semibold">Measured scales</h2>
        <Button asChild variant="outline">
          <a href={api + "/" + r.plan.id + "/export"} download>
            <Download />
            Export JSON
          </a>
        </Button>
      </div>
      {r.results.length !== r.plan.scales.length && (
        <p>
          Incomplete · {r.results.length} of {r.plan.scales.length} verified
          scales. Unfinished measurements are omitted.
        </p>
      )}
      {r.results.length > 0 && (
        <>
          <div className="flex flex-wrap items-end gap-4">
            <label>
              Chart metric
              <select
                className={field}
                value={metric}
                onChange={(e) => setMetric(e.target.value)}
              >
                {metrics.map((m) => (
                  <option key={m}>{m}</option>
                ))}
              </select>
            </label>
            <label className="py-2">
              <input
                type="checkbox"
                checked={log}
                onChange={(e) => setLog(e.target.checked)}
              />{" "}
              Log₁₀(1 + value)
            </label>
          </div>
          <p className="text-muted-foreground">
            {metric === metrics[3]
              ? "Observed speedup"
              : indexed
                ? "Baseline first · indexed second"
                : "Baseline"}{" "}
            · {log ? "logarithmic" : "linear"} axis from zero · {metric}
          </p>
          {bars.map(({ x, values }) => (
            <div
              className="grid grid-cols-[5rem_1fr] items-center gap-2"
              key={x.requested}
            >
              <strong>{fmt(x.requested)}</strong>
              <div>
                {values.map((v, i) => (
                  <div key={i} className="flex items-center gap-2">
                    <div className="h-2 flex-1 rounded-sm bg-muted">
                      <div
                        style={{
                          width: (max ? (scale(v ?? 0) * 100) / max : 0) + "%",
                        }}
                        className={
                          i
                            ? "h-full rounded-sm bg-primary"
                            : "h-full rounded-sm bg-muted-foreground"
                        }
                      />
                    </div>
                    <span className="w-16 text-right tabular-nums">
                      {v == null ? "—" : fmt(v)}
                    </span>
                  </div>
                ))}
                <small>{x.outcome}</small>
              </div>
            </div>
          ))}
          <div className="overflow-x-auto">
            <table className="w-full whitespace-nowrap text-left tabular-nums">
              <caption className="text-left text-muted-foreground">
                Verified rows and median SQL time. Blocks show hits / reads.
              </caption>
              <thead>
                <tr>
                  {[
                    "Primary",
                    "Total",
                    "Base ms",
                    "Blocks",
                    ...(indexed ? ["Indexed ms", "Blocks", "Speedup"] : []),
                    "Outcome",
                  ].map((h, i) => (
                    <th key={i} className="py-3 pr-4">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {r.results.map((x) => (
                  <tr
                    key={x.requested}
                    className="border-t [&>td]:py-3 [&>td]:pr-4"
                  >
                    <td>{fmt(x.requested)}</td>
                    <td>{fmt(x.dataset.total)}</td>
                    <td>{x.baseline.execution}</td>
                    <td>
                      {x.baseline.hits} / {x.baseline.reads}
                    </td>
                    {x.experimental && (
                      <>
                        <td>{x.experimental.execution}</td>
                        <td>
                          {x.experimental.hits} / {x.experimental.reads}
                        </td>
                        <td>
                          {x.speedup == null ? "—" : x.speedup.toFixed(2) + "×"}
                        </td>
                      </>
                    )}
                    <td>{x.outcome}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {r.results.map((x) => (
            <details
              key={x.requested}
              className="space-y-3 rounded-lg border p-3"
            >
              <summary className="cursor-pointer font-medium">
                Inspect {fmt(x.requested)} rows · {x.outcome}
              </summary>
              <p>
                {describe(x.dataset.actual)} · generated in{" "}
                {x.dataset.elapsed.toFixed(3)} s · database{" "}
                {mib(x.dataset.database_bytes)}
              </p>
              {x.change_ms != null && (
                <p>
                  Baseline change from previous scale {x.change_ms.toFixed(3)}{" "}
                  ms · {x.plan_changed ? "plan changed" : "same node types"}
                </p>
              )}
              <div className="grid gap-4 md:grid-cols-2">
                <Trace title="Baseline" p={x.baseline} />
                {x.experimental && <Trace title="Indexed" p={x.experimental} />}
              </div>
              {x.experimental && (
                <p>
                  Index build {x.build_ms?.toFixed(3)} ms ·{" "}
                  {fmt(x.size_bytes ?? 0)} bytes · observed reduction{" "}
                  {x.improvement == null
                    ? "unavailable"
                    : x.improvement.toFixed(2) + "%"}{" "}
                  · {x.equivalent ? "Result checks matched" : "Unverified"}
                </p>
              )}
              <p>{x.cleanup ? "Rollback verified" : "Cleanup unverified"}</p>
            </details>
          ))}
          <p className="text-muted-foreground">
            MAD is the median absolute deviation. A large range can make a lower
            median inconclusive. Cache warming and index creation affect the
            second measurement. These are synthetic SQL timings, not HTTP or
            production forecasts.
          </p>
        </>
      )}
    </section>
  );
}
export function ScaleLab() {
  const [detail, setDetail] = useState<SandboxDetail>();
  const [primary, setPrimary] = useState("");
  const [query, setQuery] = useState(() => drafts.scale);
  useEffect(() => {
    drafts.scale = query;
  }, [query]);
  const [presets, setPresets] = useState<number[]>([]);
  const [selected, setSelected] = useState([1000, 10000]);
  const [others, setOthers] = useState<Counts>({});
  const [seed, setSeed] = useState(42);
  const [distribution, setDistribution] = useState("uniform");
  const [warmups, setWarmups] = useState(1);
  const [repetitions, setRepetitions] = useState(3);
  const [keys, setKeys] = useState("");
  const [target, setTarget] = useState("");
  const [plan, setPlan] = useState<Plan>();
  const [confirmed, setConfirmed] = useState(false);
  const [report, setReport] = useState<Report>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("Loading sandbox");
  useEffect(()=>{if(report?.state==="completed")void save("scale",report)},[report]);
  const active = !!report && !terminal.includes(report.state);
  const disabled = active || !!busy;
  useEffect(() => {
    const c = new AbortController();
    async function load() {
      const s = await getSandboxStatus(c.signal);
      if (s.state !== "ready" || !s.sandbox_id) return;
      const d = await inspectSandbox(s.sandbox_id, c.signal);
      const limits = await request<{ scales: number[] }>(
        api + "/capabilities",
        { signal: c.signal },
      );
      if (c.signal.aborted) return;
      setPresets(limits.scales);
      setDetail(d);
      setPrimary(d.tables[0].name);
      setTarget(d.tables[0].name);
      if (
        d.tables.some(
          (t) =>
            t.name === "sandbox_subjects" &&
            t.columns.some((col) => col.name === "region_id"),
        )
      )
        setQuery(
          (q) =>
            q || "SELECT id, label FROM sandbox_subjects WHERE region_id = 42",
        );
    }
    load()
      .catch((e) => {
        if (!c.signal.aborted) setError(e.message);
      })
      .finally(() => {
        if (!c.signal.aborted) setBusy("");
      });
    return () => c.abort();
  }, []);
  useEffect(() => {
    if (!report || !active || busy) return;
    const controller = new AbortController();
    const timer = setTimeout(
      () =>
        request<Report>(api + "/" + report.plan.id, {
          signal: controller.signal,
        })
          .then((data) => {
            if (!controller.signal.aborted) {
              setReport(data);
              setError("");
            }
          })
          .catch((e) => {
            if (!controller.signal.aborted) {
              setError(e.message);
              if (e.message === "Result unavailable.") {
                setReport(undefined);
                setPlan(undefined);
                setError(
                  "Simulation unavailable. Inspect the dataset in Performance Lab before retrying.",
                );
              } else setReport({ ...report });
            }
          }),
      error ? 1800 : 400,
    );
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [report, active, busy, error]);
  function reset() {
    setPlan(undefined);
    setConfirmed(false);
    setError("");
    setReport(undefined);
  }
  const tables = detail?.tables ?? [];
  const options = tables.map((t) => <option key={t.name}>{t.name}</option>);
  const scales = selected.map((n) =>
    Object.fromEntries(
      tables.map((t) => [
        t.name,
        t.name === primary ? n : (others[n + "." + t.name] ?? 100),
      ]),
    ),
  );
  async function submit(action: "Previewing" | "Starting" | "Cancelling") {
    setBusy(action);
    setError("");
    try {
      if (action === "Previewing") {
        reset();
        setPlan(
          await request<Plan>(api + "/preview", {
            method: "POST",
            body: JSON.stringify({
              sandbox_id: detail?.sandbox_id,
              primary,
              seed,
              distribution,
              sql: query,
              scales,
              warmups,
              repetitions,
              candidate: keys.trim()
                ? {
                    table: target,
                    columns: keys.split(",").map((k) => k.trim()),
                  }
                : null,
            }),
          }),
        );
      } else if (plan) {
        const start = action === "Starting";
        setReport(
          await request<Report>(
            api + "/" + plan.id + (start ? "/start" : "/cancel"),
            {
              method: "POST",
              body: start
                ? JSON.stringify({ replace: plan.replace })
                : undefined,
            },
          ),
        );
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
          Synthetic data · Workload simulation
        </p>
        <h1 className="text-3xl font-semibold tracking-tight">Scale Lab</h1>
        <p className="mt-3 flex items-center gap-2 text-sm leading-6 text-muted-foreground">
          <ShieldCheck className="size-5 shrink-0" />
          Compare one SELECT across verified synthetic datasets. Each scale
          replaces the previous rows. Keep this page open to follow or cancel
          the run.
        </p>
      </header>
      {detail ? (
        <>
          <fieldset disabled={disabled} onChange={reset} className={panel}>
            <h2 className="text-lg font-semibold">1 · Workload</h2>
            <p>
              {detail.schema} · Sandbox {detail.sandbox_id}
            </p>
            {tables.map((t) => (
              <p key={t.name}>
                <strong>{t.name}</strong> ·{" "}
                {t.columns.map((c) => c.name).join(", ")}
              </p>
            ))}
            <label className="block">
              Sandbox SELECT
              <textarea
                rows={2}
                className={field + " font-mono"}
                maxLength={8000}
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </label>
            <p className="text-muted-foreground">
              Edit literal parameters in the query. Use synthetic values only.
              Leave index keys empty for baseline only.
            </p>
            <div className="grid gap-3 sm:grid-cols-2">
              <label>
                Index table
                <select
                  className={field}
                  value={target}
                  onChange={(e) => setTarget(e.target.value)}
                >
                  {options}
                </select>
              </label>
              <label>
                Optional B-tree keys
                <input
                  className={field}
                  placeholder="Up to three, comma-separated"
                  value={keys}
                  onChange={(e) => setKeys(e.target.value)}
                />
              </label>
            </div>
            <h2 className="text-lg font-semibold">2 · Dataset sizes</h2>
            <div className="grid gap-3 sm:grid-cols-3">
              <label>
                Primary table
                <select
                  className={field}
                  value={primary}
                  onChange={(e) => setPrimary(e.target.value)}
                >
                  {options}
                </select>
              </label>
              <label>
                Seed
                <input
                  className={field}
                  type="number"
                  min={0}
                  max={2147483647}
                  value={seed}
                  onChange={(e) => setSeed(+e.target.value)}
                />
              </label>
              <label>
                Distribution
                <select
                  className={field}
                  value={distribution}
                  onChange={(e) => setDistribution(e.target.value)}
                >
                  <option>uniform</option>
                  <option>skewed</option>
                </select>
              </label>
            </div>
            <div className="flex flex-wrap gap-3">
              {presets.map((n) => (
                <label className="rounded-md border p-2" key={n}>
                  <input
                    type="checkbox"
                    checked={selected.includes(n)}
                    onChange={(e) =>
                      setSelected(
                        e.target.checked
                          ? [...selected, n].sort((a, b) => a - b)
                          : selected.filter((k) => k !== n),
                      )
                    }
                  />{" "}
                  {fmt(n)} rows
                </label>
              ))}
            </div>
            {selected.map((n) => (
              <div className="flex flex-wrap items-end gap-3" key={n}>
                {tables
                  .filter((t) => t.name !== primary)
                  .map((t) => (
                    <label key={t.name}>
                      {t.name} at {fmt(n)}
                      <input
                        type="number"
                        className={field}
                        min={1}
                        value={others[n + "." + t.name] ?? 100}
                        onChange={(e) =>
                          setOthers({
                            ...others,
                            [n + "." + t.name]: +e.target.value,
                          })
                        }
                      />
                    </label>
                  ))}
              </div>
            ))}
            <div className="flex flex-wrap items-end gap-4">
              <label>
                Warm-ups
                <select
                  className={field}
                  value={warmups}
                  onChange={(e) => setWarmups(+e.target.value)}
                >
                  <option>1</option>
                  <option>2</option>
                </select>
              </label>
              <label>
                Measured runs
                <select
                  className={field}
                  value={repetitions}
                  onChange={(e) => setRepetitions(+e.target.value)}
                >
                  {[3, 5, 7].map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
              </label>
              <Button
                disabled={selected.length < 2 || !query.trim()}
                onClick={() => submit("Previewing")}
              >
                Preview simulation
              </Button>
            </div>
          </fieldset>
          {plan && (
            <section className={panel}>
              <h2 className="text-lg font-semibold">3 · Execution plan</h2>
              <code>{plan.query}</code>
              <p>
                Bound parameters ·{" "}
                {Object.entries(plan.parameters)
                  .map(([k, v]) => k + " " + v)
                  .join(", ") || "none"}
              </p>
              {plan.candidate ? (
                <code>{plan.candidate.definition}</code>
              ) : (
                <>
                  <p>Baseline only</p>
                  {!report &&
                    plan.suggestions.map((s) => (
                      <button
                        className="block text-left underline"
                        key={s.definition}
                        disabled={disabled}
                        onClick={() => {
                          reset();
                          setTarget(s.table);
                          setKeys(s.columns.join(", "));
                        }}
                      >
                        Use {s.definition} and preview again
                      </button>
                    ))}
                </>
              )}
              {plan.scales.map((s) => (
                <p key={s.requested}>
                  {describe(s.counts)} · {fmt(s.total)} total ·{" "}
                  {mib(s.estimate)} estimated
                </p>
              ))}
              <p>
                {fmt(plan.total)} generated rows across scales ·{" "}
                {plan.executions} SQL executions including warm-ups and result
                checks · {plan.limits.seconds} s limit
              </p>
              <p>
                Cumulative estimate {mib(plan.cumulative_estimate)} · peak
                estimate {mib(plan.peak)} / {mib(plan.budget)} budget ·{" "}
                {mib(plan.available)} available · {mib(plan.reserve)} reserve
              </p>
              <p>
                {plan.environment.server_version} · statement{" "}
                {plan.environment.statement_timeout} · lock{" "}
                {plan.environment.lock_timeout}
              </p>
              {plan.warnings.map((w) => (
                <p key={w} className="text-xs text-muted-foreground">
                  {w}
                </p>
              ))}
              {!report && (
                <>
                  {plan.replace && (
                    <label className="block rounded-md border border-warning p-3">
                      <input
                        type="checkbox"
                        checked={confirmed}
                        disabled={disabled}
                        onChange={(e) => setConfirmed(e.target.checked)}
                      />{" "}
                      Replace dataset {plan.replace} (
                      {describe(plan.previous_counts)}) in sandbox{" "}
                      {plan.sandbox_id}. Existing generated rows will be
                      removed.
                    </label>
                  )}
                  <Button
                    disabled={disabled || (!!plan.replace && !confirmed)}
                    onClick={() => submit("Starting")}
                  >
                    <Play />
                    Start simulation
                  </Button>
                </>
              )}
            </section>
          )}
        </>
      ) : (
        !busy &&
        !error && (
          <section className={panel}>
            <EmptyState
              icon={ChartNoAxesCombined}
              title="A sandbox is required"
            >
              <p className="mb-4">
                Choose which tables to recreate before comparing a query at
                different row counts.
              </p>
              <Button asChild variant="outline">
                <Link to="/lab">Open Performance Lab</Link>
              </Button>
            </EmptyState>
          </section>
        )
      )}
      {busy && (
        <p role="status" className="loading">
          {busy}…
        </p>
      )}
      {error && (
        <p role="alert" className="text-destructive">
          {error}
        </p>
      )}
      {report && (
        <>
          <section className={panel} role="status">
            <h2 className="font-semibold">Simulation · {report.state}</h2>
            <p>
              {report.results.length} of {report.plan.scales.length} completed ·{" "}
              {report.elapsed.toFixed(2)} s elapsed ·{" "}
              {report.current ? fmt(report.current) + " rows" : "Validating"}
            </p>
            {report.generated != null && (
              <p>{fmt(report.generated)} rows staged</p>
            )}
            {!!report.iteration && (
              <p>
                Execution {report.iteration} of {warmups + repetitions}
              </p>
            )}
            {active && (
              <Button
                variant="outline"
                disabled={!!busy || report.state === "cancelling"}
                onClick={() => submit("Cancelling")}
              >
                Cancel simulation
              </Button>
            )}
            {report.error && (
              <p>
                {report.error}{" "}
                <Link className="underline" to="/lab">
                  Inspect Performance Lab
                </Link>
              </p>
            )}
          </section>
          <Results report={report} />
        </>
      )}
    </div>
  );
}
