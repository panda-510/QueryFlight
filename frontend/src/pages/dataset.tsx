import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { request, type SandboxDetail } from "@/lib/sandbox-api";

interface Result {
  foreign: Record<string, Record<string, [string, string, boolean]>>;
  warnings: string[];
  state: string;
  id: string;
  total: number;
  completed: number;
  elapsed: number;
  current?: string;
  error?: string;
  counts: Record<string, number>;
  actual?: Record<string, number>;
  version: string;
  distribution: string;
  seed: number;
  order: string[];
  estimate: number;
  heap: number;
  index: number;
  available: number;
  database_bytes: number;
  reserve: number;
  budget: number;
  limits?: { budget_mib: number; reserve_mib: number; seconds: number };
}
const mib = (n: number) => (n / 1048576).toFixed(1) + " MiB";
const field = "mt-1 w-full rounded-md border bg-background p-2";
export function Dataset({ detail }: { detail: SandboxDetail }) {
  const url = "/api/sandbox/" + detail.sandbox_id + "/dataset";
  const [counts, setCounts] = useState<Record<string, number>>(() =>
    Object.fromEntries(detail.tables.map((t) => [t.name, 100])),
  );
  const [seed, setSeed] = useState(42);
  const [distribution, setDistribution] = useState("uniform");
  const [data, setData] = useState<Result>();
  const [preview, setPreview] = useState<Result>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const active = ["generating", "cancelling", "verifying"].includes(
    data?.state ?? "",
  );
  useEffect(() => {
    const controller = new AbortController();
    let timer = 0;
    async function refresh() {
      try {
        const d = await request<Result>(url, { signal: controller.signal });
        if (controller.signal.aborted) return;
        setData(d);
        if (["generating", "cancelling", "verifying"].includes(d.state))
          timer = window.setTimeout(refresh, 750);
      } catch {
        if (!controller.signal.aborted)
          setError(
            "Status unavailable. Check the sandbox service or recreate a legacy sandbox.",
          );
      }
    }
    void refresh();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [url, revision]);
  async function act(action: string) {
    if (
      action === "clear" &&
      !confirm(
        "Clear dataset " + data?.id + " from sandbox " + detail.database + "?",
      )
    )
      return;
    setBusy(true);
    setError("");
    try {
      const config = ["preview", "start"].includes(action);
      const path = config
        ? action
        : data?.id + (action === "clear" ? "?confirm=true" : "/cancel");
      const d = await request<Result>(url + "/" + path, {
        method: action === "clear" ? "DELETE" : "POST",
        body: config
          ? JSON.stringify({ counts, seed, distribution })
          : undefined,
      });
      if (action === "preview") setPreview(d);
      else {
        setPreview(undefined);
        setData(d);
        setRevision((x) => x + 1);
      }
    } catch (e) {
      setError((e as Error).message);
      setPreview(undefined);
      setRevision((x) => x + 1);
    } finally {
      setBusy(false);
    }
  }
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  const first = detail.tables[0].name;
  return (
    <section className="mt-5 space-y-4 rounded-lg border bg-card p-5 text-sm [overflow-wrap:anywhere]">
      <h2 className="text-lg font-semibold">Synthetic dataset</h2>
      <p className="text-muted-foreground">
        Sandbox · {detail.database} · Synthetic assumptions only. No source rows
        copied.
      </p>
      <p role="status">{data?.state ?? "Checking dataset…"}</p>
      {data?.state === "empty" && (
        <fieldset
          disabled={busy}
          onChange={() => setPreview(undefined)}
          className="min-w-0 space-y-4"
        >
          <div className="grid gap-3 sm:grid-cols-2">
            {detail.tables.map((t) => (
              <label key={t.name}>
                Rows · {t.name}
                <input
                  className={field}
                  type="number"
                  min={1}
                  max={1000000}
                  value={counts[t.name]}
                  onChange={(e) =>
                    setCounts({ ...counts, [t.name]: Number(e.target.value) })
                  }
                />
              </label>
            ))}
            <label>
              Seed
              <input
                className={field}
                type="number"
                min={0}
                value={seed}
                onChange={(e) => setSeed(Number(e.target.value))}
              />
            </label>
            <label>
              Distribution
              <select
                className={field}
                value={distribution}
                onChange={(e) => setDistribution(e.target.value)}
              >
                <option value="uniform">Uniform</option>
                <option value="skewed">Skewed · 80% hot group</option>
              </select>
            </label>
          </div>
          <p>Presets change only {first}</p>
          <div className="flex flex-wrap gap-2">
            {[1000, 10000, 100000, 1000000].map((n) => (
              <Button
                variant="outline"
                key={n}
                onClick={() => {
                  setCounts({ ...counts, [first]: n });
                  setPreview(undefined);
                }}
              >
                {n.toLocaleString("en-US")}
              </Button>
            ))}
          </div>
          <p>
            {total.toLocaleString("en-US")} planned rows · 1,000,000 maximum ·
            2,000 per batch · {data.limits?.budget_mib} MiB budget ·{" "}
            {data.limits?.seconds}s limit
          </p>
          <Button variant="outline" onClick={() => void act("preview")}>
            Preview generation
          </Button>
          {preview && (
            <div className="space-y-3 rounded-md bg-muted p-4">
              <p>Dependency order · {preview.order.join(" → ")}</p>
              {preview.order.map((n) => (
                <p key={n}>
                  {n} · {preview.counts[n]} rows{" "}
                  {Object.entries(preview.foreign[n]).map(
                    ([k, [parent, r]]) => (
                      <span key={k}>
                        {" "}
                        · {k} → {parent}.{r}
                      </span>
                    ),
                  )}
                </p>
              ))}
              <p>{preview.warnings.join(" ")}</p>
              <p>
                Estimated tables {mib(preview.heap)} · indexes{" "}
                {mib(preview.index)} · including safety allowance{" "}
                {mib(preview.estimate)}
              </p>
              <p>
                Measured free {mib(preview.available)} · reserve{" "}
                {mib(preview.reserve)} · soft budget {mib(preview.budget)}
              </p>
              <Button onClick={() => void act("start")}>
                Generate dataset
              </Button>
            </div>
          )}
        </fieldset>
      )}
      {active && data && (
        <>
          <progress
            className="w-full"
            value={data.completed}
            max={data.total}
          />
          <p>
            {data.current} · {data.completed} / {data.total} inserted,
            uncommitted · {data.elapsed.toFixed(2)}s ·{" "}
            {mib(data.database_bytes)} database
          </p>
          <Button
            disabled={busy || data.state === "cancelling"}
            onClick={() => void act("cancel")}
          >
            Cancel generation
          </Button>
        </>
      )}
      {data?.state === "ready" && data.actual && (
        <>
          <h3 className="font-medium text-success">
            Verified dataset · {data.total} rows
          </h3>
          <Link className="underline" to="/experiments">Test an index</Link>
          {Object.entries(data.actual).map(([n, v]) => (
            <p key={n}>
              {n} · {v} verified / {data.counts[n]} requested
            </p>
          ))}
          <p>
            {data.version} · seed {data.seed} · {data.distribution} ·{" "}
            {mib(data.database_bytes)} measured database size ·{" "}
            {data.elapsed.toFixed(3)}s generation and verification
          </p>
        </>
      )}
      {data?.id && !active && (
        <>
          <p>
            {data.error} Clear before regenerating. Interrupted work never
            resumes automatically.
          </p>
          <Button
            variant="outline"
            disabled={busy}
            onClick={() => void act("clear")}
          >
            Clear dataset
          </Button>
        </>
      )}
      {error && (
        <div role="alert">
          {error}{" "}
          <Button
            variant="outline"
            onClick={() => {
              setError("");
              setRevision((x) => x + 1);
            }}
          >
            Refresh status
          </Button>
        </div>
      )}
    </section>
  );
}
