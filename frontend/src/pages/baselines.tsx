import type { Report as HttpReport } from "./api-benchmark";
import { useLocation } from "react-router-dom";
import { read, save } from "@/lib/vault";

import { useState, useEffect } from "react";
import { Download, GitCompareArrows, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";

type Context = {
  workload: string;
  dataset: string;
  environment: string;
  revision: string;
};
type Sample = {
  id: string;
  created: string;
  context: Context;
  data: {
    source: string;
    samples: number;
    endpoint_id?: string;
    plan?: { endpoint_id: string };
  };
};
type Rule = {
  unit: string;
  absolute: number | null;
  relative: number | null;
  tolerance: number;
  required: boolean;
};
const fields = ["absolute", "relative", "tolerance"] as const;
type DraftRule = Pick<Rule, "required" | "unit"> & {
  [key in (typeof fields)[number]]: Rule[key] | string;
};
type Budget = { version: string; id: string; rules: Record<string, DraftRule> };
type Check = { compatible: boolean; differences: string[]; warnings: string[] };
type Row = {
  metric: string;
  name: string;
  state: string;
  baseline: number | null;
  current: number | null;
  delta: number | null;
  regression_pct: number | null;
  reason: string;
  unit: string;
  threshold: Rule;
};
type Report = { state: string; metrics: Row[]; compatibility: Check };
type Cap = {
  metrics: Record<string, [string, string]>;
  latest: string | null;
  max_bytes: number;
};
type Slot = "baseline" | "current";
const box = "min-w-0 rounded-lg border bg-card p-5";
const input =
  "mt-1 block w-full min-w-0 rounded-md border bg-background px-3 py-2 text-sm font-normal aria-invalid:border-destructive";
const labelPattern = /^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/;
function labelIssue(value: string, name: string) {
  if (!value.trim()) return "Enter the " + name + ".";
  if (!labelPattern.test(value))
    return "Start with a letter or digit. Use only letters, digits, dots, underscores or hyphens.";
}

// Match the server's decimal round-trip check before JSON.stringify can round a limit.
function decimalKey(text: string) {
  const [mantissa, exponent = "0"] = text.toLowerCase().split("e");
  const [whole, fraction = ""] = mantissa.split(".");
  const digits = (whole + fraction).replace(/^0+/, "");
  if (!digits) return "0";
  return (
    digits.replace(/0+$/, "") +
    "e" +
    (digits.length - fraction.length + Number(exponent))
  );
}

function checkBudget(draft: Budget) {
  const errors: Record<string, string | undefined> = {
    policy: labelIssue(draft.id, "policy ID"),
  };
  if (!Object.values(draft.rules).some((r) => r.required))
    errors.metrics = "Enable a metric and mark at least one as required.";
  const rules: Record<string, Rule> = {};
  for (const [k, r] of Object.entries(draft.rules)) {
    const rule: Rule = {
      unit: r.unit,
      required: r.required,
      absolute: null,
      relative: null,
      tolerance: 0,
    };
    for (const field of fields) {
      const text = String(r[field] ?? "");
      const id = k + "-" + field;
      if (!text) {
        if (field === "tolerance")
          errors[id] = "Enter a tolerance. Use 0 for none.";
        continue;
      }
      const value = Number(text);
      const max = r.unit === "%" ? 100 : 1e15;
      if (!/^(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(text) || value > max)
        errors[id] =
          "Enter a number between 0 and " + max.toLocaleString("en-US") + ".";
      else if (decimalKey(text) !== decimalKey(String(value)))
        errors[id] = "Use a number that can be saved without rounding.";
      else if (
        r.unit === "count" &&
        field !== "relative" &&
        !Number.isInteger(value)
      )
        errors[id] = "Enter a whole number of events.";
      else rule[field] = value;
    }
    if (!String(r.absolute ?? "") && !String(r.relative ?? "")) {
      const message = "Enter an absolute limit or a regression limit.";
      errors[k + "-absolute"] = message;
      errors[k + "-relative"] = message;
    }
    if (rule.tolerance > 0 && rule.relative === null)
      errors[k + "-tolerance"] = "Set a regression limit or use 0 tolerance.";
    rules[k] = rule;
  }
  return { errors, payload: { ...draft, rules } };
}
const fmt = (n: number | null) =>
  n === null ? "—" : Number(n.toPrecision(5)).toString();
function download(name: string, value: unknown) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob([JSON.stringify(value, null, 2)], { type: "application/json" }),
  );
  link.download = name + ".json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(
    "/api/regressions/" + path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-QueryFlight": "1" },
          body: typeof body === "string" ? body : JSON.stringify(body),
        },
  );
  if (!response.ok)
    throw Error(
      response.status === 413
        ? "File exceeds the payload limit."
        : "Check the schema, labels, metric units and completion state. Refresh if the run expired.",
    );
  return response.json();
}
function limits(r: Rule) {
  return [
    r.absolute !== null ? fmt(r.absolute) + " " + r.unit : "",
    r.relative !== null
      ? "Δ " +
        fmt(r.relative) +
        (r.unit === "%" ? " pp" : "%") +
        " · tolerance " +
        r.tolerance +
        " " +
        r.unit
      : "",
    r.required ? "Required" : "Advisory",
  ]
    .filter(Boolean)
    .join(" · ");
}
export function Baselines() {
  const runs = read<HttpReport[]>("runs", []);
  const [history, setHistory] = useState(runs);
  const [scale, setScale] = useState(() => read<unknown>("scale", null));
  const [experiment, setExperiment] = useState(() =>
    read<unknown>("experiment", null),
  );
  const [cap, setCap] = useState<Cap>();
  const [sources, setSources] = useState<Partial<Record<Slot, Sample>>>(() =>
    read("comparison", {}),
  );
  const [context, setContext] = useState<Context>({
    workload: "",
    dataset: "",
    environment: "",
    revision: "",
  });
  const { state, hash } = useLocation();
  const requested = state?.run;
  const [trace, setTrace] = useState(() =>
    requested
      ? runs.some((r) => r.id === requested)
        ? "saved-" + requested
        : "missing"
      : "",
  );
  useEffect(() => {
    if (
      !cap ||
      !["#budget", "#measurements", "#history", "#comparison"].includes(hash)
    )
      return;
    const target = document.getElementById(hash.slice(1));
    target?.focus({ preventScroll: true });
    target?.scrollIntoView({ block: "start" });
  }, [cap, hash]);
  const selected = history.find((r) => trace === "saved-" + r.id);
  const [traces, setTraces] = useState<{ trace_id: string; route: string }[]>(
    [],
  );
  const [budget, setBudget] = useState<Budget>(() =>
    read<Budget>("budget", {
      version: "qf-budget-1",
      id: "policy-v1",
      rules: {},
    }),
  );

  const [check, setCheck] = useState<Check>();
  const [report, setReport] = useState<Report | undefined>(() =>
    read("gate", undefined),
  );
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [showLabels, setShowLabels] = useState(false);
  const [showBudget, setShowBudget] = useState(false);
  const labels = Object.fromEntries(
    Object.entries(context).map(([key, value]) => [
      key,
      labelIssue(value, key),
    ]),
  );
  const { errors, payload } = checkBudget(budget);
  function validate(section: "labels" | "budget") {
    const isLabels = section === "labels";
    const issues = isLabels ? labels : errors;
    const first = Object.keys(issues).find((id) => issues[id]);
    if (!first) return true;
    setError("");
    setNote("");
    if (isLabels) setShowLabels(true);
    else setShowBudget(true);
    const control = document.getElementById("gate-" + first);
    const details = control?.closest("details");
    if (details) details.open = true;
    requestAnimationFrame(() => control?.focus());
    return false;
  }
  function attributes(id: string, issue?: string) {
    return {
      id: "gate-" + id,
      "aria-invalid": !!issue,
      "aria-describedby": issue ? "error-" + id : undefined,
    };
  }
  function feedback(id: string, issue?: string) {
    return (
      issue && (
        <span
          id={"error-" + id}
          className="mt-1 block text-xs text-destructive normal-case"
        >
          {issue}
        </span>
      )
    );
  }
  useEffect(() => {
    let active = true;
    Promise.all([
      api<Cap>("capabilities"),
      fetch("/api/traces?limit=10").then((r) => r.json()),
    ])
      .then(([c, t]) => {
        if (active) {
          setCap(c);
          setTraces(t.items ?? []);
        }
      })
      .catch(() => {
        if (active)
          setError("Cannot load local capabilities. Reload to retry.");
      });
    return () => {
      active = false;
    };
  }, []);
  function reset() {
    setNote("");
    setCheck(undefined);
    setReport(undefined);
    void save("gate", undefined);
    setError("");
  }
  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setError("");
    setNote("");
    try {
      await fn();
    } catch (e) {
      setError(
        e instanceof Error &&
          !(e instanceof SyntaxError) &&
          !(e instanceof TypeError)
          ? e.message
          : "Unable to load JSON. Check the file and local service.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function select(slot: Slot, value?: Sample) {
    if (
      slot === "baseline" &&
      sources.baseline &&
      !window.confirm(
        "Replace or clear the selected baseline? Saved files stay unchanged.",
      )
    )
      return;
    reset();
    const next = { ...sources, [slot]: value };
    await save("comparison", next);
    setSources(next);
  }
  function file(label: string, load: (text: string) => Promise<void>) {
    return (
      <label className="block min-w-0 text-xs font-medium">
        {label}
        <input
          className="mt-1 block w-full min-w-0 truncate text-xs file:mr-2 file:rounded file:border file:bg-muted file:px-2 file:py-2"
          type="file"
          accept=".json,application/json"
          onChange={(e) => {
            const f = e.target.files?.[0];
            e.target.value = "";
            if (f)
              void run(async () => {
                if (!cap || f.size > cap.max_bytes)
                  throw Error("Use JSON up to 256 KiB.");
                await load(await f.text());
              });
          }}
        />
      </label>
    );
  }
  function update(next: Budget) {
    reset();
    setBudget(next);
    const checked = checkBudget(next);
    void save(
      "budget",
      Object.values(checked.errors).some(Boolean) ? undefined : checked.payload,
    );
  }
  function change(k: string, r?: DraftRule) {
    const rules = { ...budget.rules };
    if (r) rules[k] = r;
    else delete rules[k];
    update({ ...budget, rules });
  }
  const ready = !!sources.baseline && !!sources.current;
  return (
    <div className="space-y-5 text-sm">
      <header>
        <p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-muted-foreground">
          <GitCompareArrows size={16} /> Performance gates
        </p>
        <h1 className="text-3xl font-semibold tracking-tight">Baselines</h1>
        <p className="mt-2 text-muted-foreground">
          Compare completed runs against a reviewed reference. Keep public
          labels free of secrets. Selections and valid policies resume in this
          browser. Export to share or archive.
        </p>
      </header>
      {(history.length > 0 || !!scale || !!experiment) && (
        <details
          id="history"
          tabIndex={-1}
          open={hash === "#history"}
          className={box}
        >
          <summary className="cursor-pointer font-semibold">
            Saved results · this browser
          </summary>
          <p className="my-3 text-muted-foreground">
            The last ten completed HTTP runs can be selected under Measurement.
            Export the latest scale result to import it below. The latest
            experiment summary is for reference only.
          </p>
          {history.map((r) => (
            <div key={r.id} className="flex flex-wrap items-center gap-2 py-1">
              <span className="mr-auto">
                {r.plan.endpoint_id} · {r.id.slice(0, 8)}
              </span>
              <Button
                size="sm"
                variant="outline"
                onClick={() => download("http-" + r.id, r)}
              >
                Export run
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={() => {
                  if (
                    window.confirm(
                      "Remove this saved run? Existing comparisons stay unchanged.",
                    )
                  ) {
                    const next = history.filter((item) => item !== r);
                    setHistory(next);
                    void save("runs", next);
                    if (trace === "saved-" + r.id) setTrace("missing");
                  }
                }}
              >
                Remove run
              </Button>
            </div>
          ))}
          {!!scale && (
            <Button variant="outline" onClick={() => download("scale", scale)}>
              Export last scale result
            </Button>
          )}
          {!!experiment && (
            <Button
              variant="outline"
              onClick={() => download("experiment", experiment)}
            >
              Export last index comparison
            </Button>
          )}
          {(!!experiment || !!scale) && (
            <Button
              variant="ghost"
              onClick={() => {
                if (window.confirm("Clear saved sandbox results?")) {
                  setExperiment(null);
                  setScale(null);
                  void save("experiment", undefined);
                  void save("scale", undefined);
                }
              }}
            >
              Clear sandbox results
            </Button>
          )}
        </details>
      )}
      {!cap && !error && (
        <p role="status" className="loading">
          Loading measurements…
        </p>
      )}
      <fieldset disabled={busy || !cap} className="min-w-0 space-y-5">
        <section tabIndex={-1} id="measurements" className={box}>
          <h2 className="text-lg font-semibold">01 · Choose measurements</h2>
          <details open={!ready || !!requested} className="my-4">
            <summary className="cursor-pointer font-medium">
              Public labels for new measurements
            </summary>
            <p className="my-2 text-muted-foreground">
              Change the workload ID when private inputs or request semantics
              change. Imports retain their own labels.
            </p>
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              {(Object.keys(context) as (keyof Context)[]).map((k) => (
                <label key={k} className="capitalize">
                  {k}
                  <input
                    {...attributes(k, showLabels ? labels[k] : undefined)}
                    required
                    aria-label={k}
                    className={input}
                    value={context[k]}
                    maxLength={64}
                    onChange={(e) =>
                      setContext({ ...context, [k]: e.target.value })
                    }
                  />
                  {showLabels && feedback(k, labels[k])}
                </label>
              ))}
            </div>
            <label className="mt-3 block">
              Measurement
              <select
                value={trace}
                onChange={(e) => setTrace(e.target.value)}
                className={input}
              >
                {trace === "missing" && (
                  <option disabled value="missing">
                    Saved run unavailable. Select another measurement.
                  </option>
                )}
                <option value="">
                  {cap?.latest
                    ? "Latest completed HTTP benchmark"
                    : "No completed HTTP benchmark available"}
                </option>
                {history.map((r) => (
                  <option key={r.id} value={"saved-" + r.id}>
                    Saved · {r.plan.endpoint_id} · {r.id.slice(0, 8)}
                  </option>
                ))}
                {traces.map((t) => (
                  <option value={t.trace_id} key={t.trace_id}>
                    {t.route} · {t.trace_id.slice(0, 8)}
                  </option>
                ))}
              </select>
            </label>
          </details>
          {selected && (
            <p className="mb-4 text-sm [overflow-wrap:anywhere]">
              Selected run · {selected.plan.endpoint_id} ·{" "}
              {selected.measured.successful} successful ·{" "}
              {selected.measured.failed} failed.{" "}
              {Object.entries(selected.measured.statuses)
                .map(([code, count]) => "HTTP " + code + " × " + count)
                .join(", ")}{" "}
              {Object.entries(selected.measured.errors)
                .map(([reason, count]) => reason + " × " + count)
                .join(", ")}
            </p>
          )}
          <div className="grid gap-4 lg:grid-cols-2">
            {(["baseline", "current"] as Slot[]).map((slot) => {
              const value = sources[slot];
              return (
                <div
                  key={slot}
                  className="min-w-0 space-y-3 rounded-md border p-4"
                >
                  <h3 className="font-semibold">
                    {slot === "baseline"
                      ? "Approved reference"
                      : "Current result"}
                  </h3>
                  {value ? (
                    <>
                      <p className="break-all font-mono text-xs">
                        {value.data.plan?.endpoint_id ?? value.data.endpoint_id}{" "}
                        · {value.data.samples}{" "}
                        {value.data.samples === 1 ? "sample" : "samples"} ·{" "}
                        {value.context.environment} · {value.context.revision}
                      </p>
                      <details>
                        <summary className="cursor-pointer text-muted-foreground">
                          Inspect workload and metrics
                        </summary>
                        <pre className="max-h-64 overflow-auto p-2 text-xs">
                          {JSON.stringify(value, null, 2)}
                        </pre>
                      </details>
                    </>
                  ) : (
                    <p className="text-muted-foreground">
                      Select a completed run or load a file.
                    </p>
                  )}
                  <div className="flex flex-wrap gap-2">
                    <Button
                      size="sm"
                      disabled={trace === "missing" || (!trace && !cap?.latest)}
                      onClick={() =>
                        validate("labels") &&
                        run(async () =>
                          select(
                            slot,
                            await api<Sample>("create", {
                              context,
                              ...(trace.startsWith("saved-")
                                ? {
                                    result: history.find(
                                      (r) => r.id === trace.slice(6),
                                    ),
                                  }
                                : trace
                                  ? { trace }
                                  : { job: cap?.latest }),
                            }),
                          ),
                        )
                      }
                    >
                      {slot === "baseline" ? "Create baseline" : "Use current"}
                    </Button>
                    {value && (
                      <>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => download(slot, value)}
                        >
                          <Download />
                          Export {slot}
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => select(slot)}
                        >
                          Clear {slot}
                        </Button>
                      </>
                    )}
                  </div>
                  {file("Import " + slot, async (text) => {
                    const raw = JSON.parse(text);
                    const measurement = ["qf-http-1", "qf-scale-1"].includes(
                      raw?.version,
                    );
                    if (measurement && !validate("labels")) return;
                    await select(
                      slot,
                      measurement
                        ? await api<Sample>(
                            "create",
                            '{"context":' +
                              JSON.stringify(context) +
                              ',"result":' +
                              text +
                              "}",
                          )
                        : await api<Sample>("import", text),
                    );
                  })}
                </div>
              );
            })}
          </div>
        </section>
        <section tabIndex={-1} id="budget" className={box}>
          <h2 className="text-lg font-semibold">
            02 · Set performance budgets
          </h2>
          <p className="my-2 text-muted-foreground">
            Enable at least one required metric. Hard limits always apply.
            Relative limits use percentage points for rates. Tolerance applies
            only to relative checks. Invalid edits clear the saved policy but
            stay in this form until you leave.
          </p>
          <div className="my-4 flex flex-wrap items-end gap-3">
            <label>
              Policy ID
              <input
                {...attributes(
                  "policy",
                  showBudget ? errors.policy : undefined,
                )}
                required
                maxLength={64}
                aria-label="Policy ID"
                className={input}
                value={budget.id}
                onChange={(e) => update({ ...budget, id: e.target.value })}
              />
              {showBudget && feedback("policy", errors.policy)}
            </label>
            {file("Import budget", async (text) =>
              update(await api<Budget>("budget", text)),
            )}
            <Button
              variant="outline"
              onClick={() =>
                validate("budget") &&
                run(async () => {
                  await api("budget", payload);
                  setNote("Budget valid.");
                })
              }
            >
              Validate budget
            </Button>
            <Button
              variant="outline"
              onClick={() =>
                validate("budget") &&
                run(async () =>
                  download("budget", await api("budget", payload)),
                )
              }
            >
              Export budget
            </Button>
          </div>
          {showBudget && feedback("metrics", errors.metrics)}
          <div
            {...attributes("metrics", showBudget ? errors.metrics : undefined)}
            role="group"
            aria-label="Budget metrics"
            tabIndex={-1}
            className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3 aria-invalid:rounded aria-invalid:border aria-invalid:border-destructive"
          >
            {Object.entries(cap?.metrics ?? {}).map(([k, [name, unit]]) => (
              <label
                key={k}
                className="flex items-center gap-2 rounded border p-2.5"
              >
                <input
                  type="checkbox"
                  checked={!!budget.rules[k]}
                  onChange={(e) =>
                    change(
                      k,
                      e.target.checked
                        ? {
                            unit,
                            required: true,
                            absolute: null,
                            relative: null,
                            tolerance: 0,
                          }
                        : undefined,
                    )
                  }
                />
                {name}{" "}
                <span className="ml-auto text-xs text-muted-foreground">
                  {unit}
                </span>
              </label>
            ))}
          </div>
          {Object.entries(budget.rules).map(([k, r]) => {
            const name = cap?.metrics[k][0];
            return (
              <fieldset
                key={k}
                className="mt-4 grid min-w-0 items-end gap-3 rounded border p-3 sm:grid-cols-2 xl:grid-cols-4"
              >
                <legend className="px-1 font-semibold">{name}</legend>
                {fields.map((field) => {
                  const id = k + "-" + field;
                  const issue = showBudget ? errors[id] : undefined;
                  return (
                    <label key={field}>
                      {field === "absolute"
                        ? k === "rps"
                          ? "Minimum"
                          : "Maximum"
                        : field === "relative"
                          ? "Regression"
                          : "Tolerance"}{" "}
                      (
                      {field === "relative"
                        ? r.unit === "%"
                          ? "pp"
                          : "%"
                        : r.unit}
                      )
                      <input
                        {...attributes(id, issue)}
                        aria-label={name + " " + field}
                        className={input}
                        inputMode="decimal"
                        required={field === "tolerance"}
                        value={r[field] ?? ""}
                        onChange={(e) =>
                          change(k, {
                            ...r,
                            [field]: e.target.value,
                          })
                        }
                      />
                      {feedback(id, issue)}
                    </label>
                  );
                })}
                <label className="flex items-center gap-2 py-2">
                  <input
                    type="checkbox"
                    checked={r.required}
                    onChange={(e) =>
                      change(k, { ...r, required: e.target.checked })
                    }
                  />
                  Required
                </label>
              </fieldset>
            );
          })}
        </section>
        <div className="flex flex-wrap gap-3">
          <Button
            variant="outline"
            disabled={!ready}
            onClick={() =>
              run(async () => setCheck(await api<Check>("preview", sources)))
            }
          >
            Preview compatibility
          </Button>
          <Button
            disabled={!ready}
            onClick={() =>
              validate("budget") &&
              run(async () => {
                setReport(undefined);
                void save("gate", undefined);
                const r = await api<Report>("evaluate", {
                  ...sources,
                  budget: payload,
                });
                setCheck(r.compatibility);
                await save("gate", r);
                setReport(r);
              })
            }
          >
            <ShieldCheck />
            Evaluate budget
          </Button>
        </div>
      </fieldset>
      {busy && <p role="status">Checking…</p>}
      {error && (
        <p role="alert" className="rounded border border-destructive p-3">
          {error}
        </p>
      )}
      {note && <p role="status">{note}</p>}
      {check && (
        <div role="status" className="space-y-1">
          <strong>
            {check.compatible
              ? "Compatible workloads"
              : "Incompatible workloads"}
          </strong>{" "}
          {check.differences.join(", ")}
          {check.warnings.map((w) => (
            <p key={w}>{w}</p>
          ))}
        </div>
      )}
      {report && (
        <section id="comparison" tabIndex={-1} className={box}>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-xl font-semibold">Gate · {report.state}</h2>
              <p className="text-muted-foreground break-all">
                {sources.current?.context.environment} ·{" "}
                {sources.baseline?.context.revision} →{" "}
                {sources.current?.context.revision}
              </p>
            </div>
            <Button
              variant="outline"
              onClick={() => download("report", report)}
            >
              <Download />
              Export report
            </Button>
          </div>
          <div
            role="region"
            aria-label="Metric results"
            tabIndex={0}
            className="overflow-x-auto"
          >
            <table className="w-full text-left text-sm">
              <thead>
                <tr>
                  {[
                    "Metric",
                    "Baseline",
                    "Current",
                    "Δ current",
                    "Regression",
                    "Limits",
                    "Result",
                  ].map((h) => (
                    <th className="p-2" key={h}>
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {report.metrics.map((r) => (
                  <tr key={r.metric} className="border-t align-top">
                    <th className="p-2">
                      {r.name} ({r.unit})
                    </th>
                    {[r.baseline, r.current, r.delta].map((n, i) => (
                      <td key={i} className="p-2 font-mono">
                        {fmt(n)}
                      </td>
                    ))}
                    <td className="p-2">
                      {r.regression_pct === null
                        ? "—"
                        : fmt(r.regression_pct) + "%"}
                    </td>
                    <td className="min-w-36 p-2">{limits(r.threshold)}</td>
                    <td className="min-w-44 p-2">
                      <strong
                        className={
                          r.state === "passed"
                            ? "text-success"
                            : "text-destructive"
                        }
                      >
                        {r.state}
                      </strong>
                      <p>{r.reason}</p>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {report.metrics.some((r) => r.state === "failed") && (
            <p className="mt-4 text-sm">
              {report.metrics.some(
                (r) => r.state === "failed" && r.threshold.required,
              )
                ? "A required limit failed. Hold the change and check the affected metrics."
                : "An advisory limit failed. Review the flagged measurements separately from the required checks."}{" "}
              Verify the dataset and load, then repeat under matching conditions
              before changing the policy.
            </p>
          )}
          <p className="mt-3 text-xs text-muted-foreground">
            Negative regression means improvement. Check errors and statuses
            before interpreting faster responses. Timing is based on one trial.
          </p>
          <div className="mt-3 flex flex-wrap gap-4 text-sm text-link underline">
            <a href="#budget">Review and export budget</a>
            <a
              href="https://github.com/panda-510/QueryFlight/blob/develop/docs/CI_INTEGRATION.md"
              target="_blank"
              rel="noreferrer"
            >
              Configure the CI gate ↗
            </a>
          </div>
        </section>
      )}
    </div>
  );
}
