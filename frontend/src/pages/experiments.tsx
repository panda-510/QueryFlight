import { useEffect, useState } from "react";
import {save} from "@/lib/vault";
import { drafts } from "@/lib/workspace";
import { Link } from "react-router-dom";
import { Play, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { getSandboxStatus, request } from "@/lib/sandbox-api";

type Dataset = {
  state: string;
  verified: boolean;
  id: string;
  sandbox_id: string;
  total: number;
  seed: number;
  columns: Record<string, Record<string, string>>;
};
type Candidate = {
  table: string;
  columns: string[];
  definition: string;
  predicates: string[];
  overlap: string[];
  reason: string;
  limitation: string;
};
type Profile = {
  execution: number;
  planning: number;
  hits: number;
  reads: number;
  samples: number[];
  nodes: {
    kind: string;
    depth: number;
    estimated: number;
    actual: number;
    loops: number;
    index: string | null;
    relation: string | null;
  }[];
};
type Comparison = {
  baseline: Profile;
  experimental: Profile;
  outcome: string;
  saved_ms: number;
  speedup: number | null;
  improvement: number | null;
  size_bytes: number;
  build_ms: number;
  used: boolean;
  planning_delta: number;
  hits_delta: number;
  reads_delta: number;
};
type Job = {
  id: string;
  state: string;
  phase: string;
  message?: string;
  candidate?: Candidate;
  result?: Comparison;
  cleanup: boolean;
};
const field =
  "mt-2 w-full rounded-md border bg-background p-2 font-mono text-sm";
const panel = "space-y-4 rounded-lg border bg-card p-5";
const api = "/api/experiments";
function Results({ result: r }: { result: Comparison }) {
  const peak = Math.max(r.baseline.execution, r.experimental.execution, 0.001);
  return (
    <section className={panel}>
      <h2 className="text-xl font-semibold capitalize">{r.outcome}</h2>
      <p className="tabular-nums">
        {r.improvement === null ? (
          "Ratio unavailable"
        ) : (
          <>
            Median {Math.abs(r.improvement).toFixed(1)}%{" "}
            {r.improvement >= 0 ? "lower" : "higher"} · {r.speedup?.toFixed(2)}×
            baseline speed · {Math.abs(r.saved_ms).toFixed(3)} ms {r.saved_ms >= 0 ? "saved" : "added"}
          </>
        )}
      </p>
      <p className="text-sm leading-6">
        {r.outcome === "inconclusive"
          ? "The measurements do not establish a reliable change. Inspect the sample spread and repeat with the same seed."
          : !r.used
            ? "Check how many rows matched the filter and compare the scan nodes before attributing any timing change to the index."
            : r.outcome === "improved"
              ? "Check whether the reduction repeats on representative synthetic data. Weigh the read benefit against build time, storage and future write costs."
              : "The index did not establish a read benefit. Compare actual row counts and block reads before testing another candidate."}
      </p>
      <div className="grid gap-6 md:grid-cols-2">
        {[r.baseline, r.experimental].map((p, i) => (
          <div key={i} className="min-w-0 space-y-2">
            <h3 className="font-medium">{i ? "With index" : "Baseline"}</h3>
            <strong className="text-2xl tabular-nums">
              {p.execution.toFixed(3)} ms
            </strong>
            <div className="h-2 rounded bg-muted">
              <div
                className={
                  i
                    ? "h-full rounded bg-primary"
                    : "h-full rounded bg-muted-foreground"
                }
                style={{ width: (100 * p.execution) / peak + "%" }}
              />
            </div>
            <p>Samples · {p.samples.join(" / ")} ms</p>
            <p>Planning · {p.planning} ms</p>
            <p>
              Shared blocks · {p.hits} hits / {p.reads} reads
            </p>
            <ol className="divide-y rounded-md border bg-muted/40 px-3">
              {p.nodes.map((n, k) => (
                <li
                  key={k}
                  className="py-2"
                  style={{ paddingLeft: Math.min(n.depth, 5) * 10 }}
                >
                  <code>
                    {n.kind} {n.relation} {n.index}
                  </code>
                  <p className="text-xs text-muted-foreground">
                    {n.estimated} estimated · {n.actual} actual rows per loop ·{" "}
                    {n.loops} loops
                  </p>
                </li>
              ))}
            </ol>
          </div>
        ))}
      </div>
      <p>
        Change with index · {r.planning_delta.toFixed(3)} ms planning ·{" "}
        {r.hits_delta} hits · {r.reads_delta} reads
      </p>
      <p>
        {r.used
          ? "The median plan used the candidate."
          : "PostgreSQL skipped the candidate. A scan can cost less on small or unselective datasets."}{" "}
        Build · {r.build_ms.toFixed(3)} ms · {r.size_bytes.toLocaleString()}{" "}
        bytes
      </p>
      <p className="text-muted-foreground">
        One warm-up and three timed runs per side, baseline first. Plans and
        blocks come from the median execution. Cache warming and noise affect
        comparisons. Large sample spreads are inconclusive. Synthetic results
        exclude production write costs.
      </p>
    </section>
  );
}
export function Experiments() {
  const [query, setQuery] = useState(() => drafts.experiment);
  useEffect(() => {
    drafts.experiment = query;
  }, [query]);
  const [data, setData] = useState<Dataset>();
  const [busy, setBusy] = useState("Loading dataset");
  const [error, setError] = useState("");
  const [choices, setChoices] = useState<Candidate[]>();
  const [table, setTable] = useState("");
  const [keys, setKeys] = useState("");
  const [job, setJob] = useState<Job>();
  useEffect(()=>{if(job?.result && job.cleanup)void save("experiment",{id:job.id,result:job.result,cleanup:job.cleanup})},[job]);
  const active = job?.state === "running" || job?.state === "cancelling";
  const disabled = !!busy || active;
  const columns = keys.split(",").map((k) => k.trim());
  const valid =
    table &&
    columns.length <= 3 &&
    new Set(columns).size === columns.length &&
    columns.every(
      (k) => data?.columns[table] && Object.hasOwn(data.columns[table], k),
    );
  useEffect(() => {
    const ctrl = new AbortController();
    async function load() {
      const s = await getSandboxStatus(ctrl.signal);
      if (s.state !== "ready") return;
      const d = await request<Dataset>(
        "/api/sandbox/" + s.sandbox_id + "/dataset",
        { signal: ctrl.signal },
      );
      if (
        !ctrl.signal.aborted &&
        d.state === "ready" &&
        d.verified &&
        d.sandbox_id === s.sandbox_id
      ) {
        setData(d);
        if (d.columns.sandbox_subjects?.region_id)
          setQuery(
            (q) =>
              q ||
              "SELECT id, label FROM sandbox_subjects WHERE region_id = 42",
          );
      }
    }
    load()
      .catch((e) => {
        if (!ctrl.signal.aborted) setError(e.message);
      })
      .finally(() => {
        if (!ctrl.signal.aborted) setBusy("");
      });
    return () => ctrl.abort();
  }, []);
  useEffect(() => {
    if (!active || !job) return;
    const controller = new AbortController();
    const timer = setTimeout(
      () =>
        request<Job>(api + "/" + job.id, { signal: controller.signal })
          .then((j) => {
            if (!controller.signal.aborted) {
              setJob(j);
              setError("");
            }
          })
          .catch((e) => {
            if (!controller.signal.aborted) {
              setError(e.message);
              setJob({ ...job });
            }
          }),
      error ? 1500 : 350,
    );
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [job, active, error]);
  function choose(c?: Candidate) {
    setTable(c?.table ?? "");
    setKeys(c?.columns.join(", ") ?? "");
    setJob(undefined);
    setError("");
  }
  async function action(mode: "Reviewing" | "Starting" | "Cancelling") {
    setBusy(mode);
    setError("");
    const selection = {
      sandbox_id: data?.sandbox_id,
      dataset_id: data?.id,
      sql: query,
    };
    try {
      if (mode === "Reviewing") {
        const list = await request<Candidate[]>(api + "/candidates", {
          method: "POST",
          body: JSON.stringify(selection),
        });
        setChoices(list);
        choose(list[0]);
      } else if (mode === "Starting") {
        setJob(
          await request<Job>(api, {
            method: "POST",
            body: JSON.stringify({ ...selection, table, columns }),
          }),
        );
      } else {
        setJob(
          await request<Job>(api + "/" + job?.id + "/cancel", {
            method: "POST",
          }),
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
          Synthetic data · Index comparison
        </p>
        <h1 className="text-3xl font-semibold tracking-tight">
          Index Experiments
        </h1>
        <p className="mt-3 flex items-center gap-2 text-sm leading-6 text-muted-foreground">
          <ShieldCheck className="size-5 shrink-0" />
          Synthetic data only. Temporary B-tree changes roll back automatically.
        </p>
      </header>
      <section className={panel}>
        <label className="block font-medium">
          1 · Sandbox SELECT
          <textarea
            className={field}
            rows={3}
            maxLength={8000}
            disabled={disabled}
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setChoices(undefined);
              choose();
            }}
            placeholder="Enter a selective query using your sandbox columns"
          />
        </label>
        <h2 className="font-medium">2 · Verified dataset</h2>
        {data ? (
          <>
            <p>
              {data.total.toLocaleString()} rows · seed {data.seed} ·{" "}
              {data.id.slice(0, 8)}
            </p>
            {Object.entries(data.columns).map(([t, cols]) => (
              <p key={t}>
                <strong>{t}</strong> · {Object.keys(cols).join(", ")}
              </p>
            ))}
            <Button
              disabled={disabled || !query.trim()}
              onClick={() => action("Reviewing")}
            >
              Review candidates
            </Button>
          </>
        ) : (
          !busy && (
            <Link className="underline" to="/lab">
              Generate a verified dataset in Performance Lab
            </Link>
          )
        )}
      </section>
      {choices && (
        <section className={panel}>
          <h2 className="font-medium">
            3 · Choose a candidate or edit the keys
          </h2>
          {!choices.length && (
            <p>
              No uncovered leading keys suggested. Check existing indexes and
              predicates.
            </p>
          )}
          {choices.map((c) => (
            <button
              key={c.definition}
              className="block w-full space-y-2 rounded-md border p-3 text-left hover:bg-muted aria-pressed:border-primary"
              disabled={disabled}
              aria-pressed={
                c.table === table && c.columns.join() === columns.join()
              }
              onClick={() => choose(c)}
            >
              <code>{c.definition}</code>
              <span className="block">
                {c.predicates.join(" · ")} · Overlap:{" "}
                {c.overlap.join(", ") || "none"}
              </span>
              <span className="block text-muted-foreground">
                {c.reason} {c.limitation}
              </span>
            </button>
          ))}
          <div className="grid gap-3 md:grid-cols-2">
            <label>
              Table
              <select
                className={field}
                value={table}
                disabled={disabled}
                onChange={(e) => {
                  choose();
                  setTable(e.target.value);
                }}
              >
                <option value="">Select table</option>
                {Object.keys(data?.columns ?? {}).map((t) => (
                  <option key={t}>{t}</option>
                ))}
              </select>
            </label>
            <label>
              Ordered keys · up to three, comma-separated
              <input
                className={field}
                value={keys}
                disabled={disabled}
                onChange={(e) => {
                  setKeys(e.target.value);
                  setJob(undefined);
                }}
              />
            </label>
          </div>
          <Button
            disabled={disabled || !valid}
            onClick={() => action("Starting")}
          >
            <Play />
            Run experiment
          </Button>
        </section>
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
      {job && (
        <div role="status" className="space-y-2">
          <p>
            {job.state} · {job.phase} {job.message}
          </p>
          {active ? (
            <Button
              variant="outline"
              disabled={!!busy || job.state === "cancelling"}
              onClick={() => action("Cancelling")}
            >
              Cancel experiment
            </Button>
          ) : (
            <p>
              {job.cleanup
                ? "Rollback verified"
                : "Cleanup not verified or no changes attempted"}
            </p>
          )}
          <code>{job.candidate?.definition}</code>
        </div>
      )}
      {job?.result && <Results result={job.result} />}
    </div>
  );
}
