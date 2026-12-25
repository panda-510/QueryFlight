import { useState, useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import { FileInput, ShieldCheck, Library, ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { request } from "@/lib/sandbox-api";
import { save } from "@/lib/vault";
import {
  saveLibrary,
  library,
  type Collection,
  type Operation,
} from "@/lib/imported";
import { setupPost } from "./connections";

const field =
  "mt-1 block w-full min-w-0 rounded-md border bg-background px-3 py-2 text-sm font-normal";
const panel = "min-w-0 space-y-4 rounded-lg border bg-card p-5";
type Registration = { origin: string; ip: string; configured: boolean };
export type Targets = {
  targets: Record<string, string>;
  saved?: Record<string, string>;
  stale?: string[];
  damaged?: boolean;
};
function describe(op: Operation) {
  if (op.unsupported) return op.unsupported;
  const vars = Array.from(
    new Set(
      JSON.stringify([op.base, op.params, op.query, op.headers, op.body]).match(
        /\{\{[\w.-]+\}\}/g,
      ) ?? [],
    ),
  );
  return [
    op.base || "Base URL required",
    op.kind === "none"
      ? "No authentication"
      : "Requires " + op.kind + " " + op.key,
    vars.length ? "Fill " + vars.join(", ") : "",
    op.description,
  ]
    .filter(Boolean)
    .join(" · ");
}
export function Collections() {
  const navigate = useNavigate();
  const [origin, setOrigin] = useState("");
  const [resolved, setResolved] = useState<Registration>();
  const [targets, setTargets] = useState<Targets>({ targets: {} });
  const [url, setUrl] = useState("");
  const [pending, setPending] = useState<Collection>();
  const [chosen, setChosen] = useState<number[]>([]);
  const [collections, setCollections] = useState(library.collections);
  const [index, setIndex] = useState(() => library.selection?.index ?? 0);
  const [op, setOp] = useState(() => library.selection?.op);
  const [base, setBase] = useState(() => library.selection?.base ?? "");
  const [id, setId] = useState(() => library.selection?.id ?? "");
  const [search, setSearch] = useState(() => library.selection?.search ?? "");
  const [method, setMethod] = useState(() => library.selection?.method ?? "");
  const [busy, setBusy] = useState("Loading registrations");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const current = collections[index];
  useEffect(() => {
    void save("selection", {
      index,
      position: op && current ? current.items.indexOf(op) : -1,
    });
    library.selection = { index, op, base, id, search, method };
  }, [index, op, base, id, search, method, current]);
  useEffect(() => {
    const ctrl = new AbortController();
    request<Targets>("/api/setup/targets", { signal: ctrl.signal })
      .then((t) => {
        if (!ctrl.signal.aborted) setTargets(t);
      })
      .catch(() => {
        if (!ctrl.signal.aborted)
          setError("Could not list authorized targets. Reload to retry.");
      })
      .finally(() => {
        if (!ctrl.signal.aborted) setBusy("");
      });
    return () => ctrl.abort();
  }, []);
  async function perform(label: string, work: () => Promise<void>) {
    if (busy) return;
    setError("");
    if (label === "Checking DNS") setResolved(undefined);
    setBusy(label);
    setMessage("");
    try {
      await work();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Setup failed.");
    } finally {
      setBusy("");
    }
  }
  async function update(items: Collection[]) {
    await saveLibrary(items);
    setCollections(items);
  }
  function show(i: number) {
    setIndex(i);
    setBase("");
    setId("");
    setOp(undefined);
    setMethod("");
    setSearch("");
  }
  async function preview(file?: File) {
    setPending(undefined);
    setChosen([]);
    await perform("Parsing document", async () => {
      if (file && file.size > 262144) throw Error("Use a file up to 256 KiB.");
      const result = await setupPost<Collection>(
        "import",
        file ? { text: await file.text() } : { url },
      );
      setPending(result);
    });
  }
  function select(o: Operation) {
    setOp(o);
    setBase(o.base);
    setId("");
    setError("");
  }
  function handoff() {
    if (!op) return;
    try {
      const u = new URL(base);
      if (
        !["http:", "https:"].includes(u.protocol) ||
        /[\\@?#{}\s]/.test(base) ||
        !base.startsWith(u.protocol + "//") ||
        u.username ||
        u.password
      )
        throw Error();
      if (!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/.test(id))
        return setError(
          "Enter a stable public ID using letters, numbers, dots, underscores or hyphens.",
        );
      library.pending = { op, base: base.replace(/\/$/, ""), id };
      navigate("/benchmarks");
    } catch {
      setError(
        "Resolve the base URL first. Use HTTP(S) without credentials, query or fragments.",
      );
    }
  }
  return (
    <div className="space-y-5 text-sm [overflow-wrap:anywhere]">
      <header>
        <p className="mb-2 text-xs font-semibold uppercase tracking-widest text-muted-foreground">
          API-only mode
        </p>
        <h1 className="text-3xl font-semibold tracking-tight">
          API Collections
        </h1>
        <p className="mt-2 max-w-3xl text-muted-foreground">
          Import definitions without executing operations. Benchmark one
          reviewed endpoint at a time. Requests reach your real application and
          its own database.{" "}
          <Link className="underline" to="/benchmarks">
            Configure manually
          </Link>
        </p>
      </header>
      <fieldset disabled={!!busy} className="min-w-0 space-y-5">
        <div className="grid gap-4 xl:grid-cols-2">
          <section className={panel}>
            <h2 className="flex items-center gap-2 text-lg font-semibold">
              <ShieldCheck size={18} />
              Authorize a test origin
            </h2>
            <p className="text-muted-foreground">
              Authorize only a dedicated development service. All paths and
              supported methods become eligible across restarts. Each use checks
              the complete DNS set and pinned IP. Revoke before changing
              destinations.
            </p>
            <label className="block">
              Target origin
              <input
                className={field}
                autoComplete="off"
                placeholder="https://api.example.test"
                value={origin}
                onChange={(e) => {
                  setOrigin(e.target.value);
                  setResolved(undefined);
                  setMessage("");
                }}
              />
            </label>
            <Button
              variant="outline"
              disabled={!origin.trim()}
              onClick={() =>
                perform("Checking DNS", async () =>
                  setResolved(
                    await setupPost<Registration>("targets/inspect", {
                      origin,
                    }),
                  ),
                )
              }
            >
              Inspect origin
            </Button>
            {resolved && (
              <div className="space-y-2 rounded-md border bg-muted p-3">
                <p>
                  {resolved.origin} → {resolved.ip}
                </p>
                {resolved.configured ? (
                  <p>
                    Operator-managed origin. Validate the endpoint in API
                    Benchmark.
                  </p>
                ) : (
                  <Button
                    onClick={() =>
                      perform("Registering", async () => {
                        if (
                          !window.confirm(
                            "Save authorization across restarts for every route on " +
                              resolved.origin +
                              " at " +
                              resolved.ip +
                              "?",
                          )
                        )
                          return;
                        setTargets(
                          await setupPost<Targets>("targets/register", {
                            origin,
                            ip: resolved.ip,
                            save: true,
                            confirm: true,
                          }),
                        );
                        setResolved(undefined);
                        setMessage("Origin authorized.");
                      })
                    }
                  >
                    Authorize origin
                  </Button>
                )}
              </div>
            )}
            {targets.damaged && (
              <p role="alert">
                Invalid registrations were blocked.{" "}
                <Button
                  variant="outline"
                  onClick={() =>
                    perform("Removing invalid registrations", async () => {
                      if (
                        window.confirm(
                          "Remove only unreadable origin registrations?",
                        )
                      )
                        setTargets(
                          await setupPost<Targets>("targets/recover", {
                            origin: "",
                            confirm: true,
                          }),
                        );
                    })
                  }
                >
                  Remove invalid registrations
                </Button>
              </p>
            )}
            {Object.entries(targets.targets).map(([target, ip]) => (
              <div
                key={target}
                className="flex flex-wrap items-center justify-between gap-2"
              >
                <span>
                  {targets.stale?.includes(target)
                    ? "Expired · revoke and inspect again"
                    : targets.saved?.[target]
                      ? "Saved · approved " +
                        new Date(targets.saved[target]).toLocaleString()
                      : "Session only"}{" "}
                  · {target} → {ip}
                </span>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    perform("Revoking", async () => {
                      if (window.confirm("Revoke " + target + "?")) {
                        setTargets(
                          await setupPost<Targets>("targets/revoke", {
                            origin: target,
                            ip,
                            confirm: true,
                          }),
                        );
                        setMessage("Authorization revoked.");
                      }
                    })
                  }
                >
                  Revoke
                </Button>
              </div>
            ))}
          </section>
          <section className={panel}>
            <h2 className="flex items-center gap-2 text-lg font-semibold">
              <FileInput size={18} />
              Import APIs
            </h2>
            <p className="text-muted-foreground">
              Use a direct Swagger or OpenAPI document, or a Postman collection.
              Review trusted files only. Maximum 256 KiB. No scripts or remote
              references.
            </p>
            <label className="block">
              Specification URL
              <input
                className={field}
                value={url}
                autoComplete="off"
                placeholder="https://api.example.test/openapi.json"
                onChange={(e) => {
                  setUrl(e.target.value);
                  setPending(undefined);
                }}
              />
            </label>
            <Button variant="outline" disabled={!url} onClick={() => preview()}>
              Preview URL
            </Button>
            <label className="block">
              OpenAPI JSON, YAML or Postman JSON
              <input
                className="mt-2 block w-full min-w-0 truncate file:mr-2 file:rounded file:border file:bg-muted file:px-3 file:py-2"
                type="file"
                accept=".json,.yaml,.yml"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  e.target.value = "";
                  if (file) void preview(file);
                }}
              />
            </label>
          </section>
        </div>
        {busy && <p role="status">{busy}…</p>}
        {error && (
          <p role="alert" className="rounded border border-destructive p-3">
            {error}
          </p>
        )}
        {message && (
          <p role="status" className="text-success">
            {message}
          </p>
        )}
        {pending && (
          <section className={panel}>
            <h2 className="text-lg font-semibold">
              {pending.title} · {pending.format} {pending.version}
            </h2>
            <p>
              {pending.items.length} discovered ·{" "}
              {pending.items.filter((o) => !o.unsupported).length} supported ·{" "}
              {pending.items.filter((o) => o.unsupported).length} unsupported
            </p>
            {pending.warnings.map((w) => (
              <p key={w} className="text-muted-foreground">
                {w}
              </p>
            ))}
            <div className="max-h-96 divide-y overflow-auto">
              {pending.items.map((o, i) => (
                <label className="flex gap-3 py-3" key={i}>
                  <input
                    type="checkbox"
                    disabled={!!o.unsupported}
                    checked={chosen.includes(i)}
                    onChange={(e) =>
                      setChosen(
                        e.target.checked
                          ? [...chosen, i]
                          : chosen.filter((n) => n !== i),
                      )
                    }
                  />
                  <span>
                    <strong>
                      {o.method} {o.folder}
                      {o.name}
                    </strong>{" "}
                    {o.path}
                    <span className="mt-1 block text-xs text-muted-foreground">
                      {describe(o)}
                    </span>
                  </span>
                </label>
              ))}
            </div>
            <Button
              disabled={!chosen.length || collections.length >= 5}
              onClick={() =>
                perform("Saving collection", async () => {
                  const items = pending.items.filter((_, i) =>
                    chosen.includes(i),
                  );
                  await update([...collections, { ...pending, items }]);
                  show(collections.length);
                  setPending(undefined);
                  setMessage("Collection imported.");
                })
              }
            >
              Import selected ({chosen.length})
            </Button>
          </section>
        )}
        <section className={panel}>
          <h2 className="flex items-center gap-2 text-lg font-semibold">
            <Library size={18} />
            Saved collections
          </h2>
          <p className="text-muted-foreground">
            Save up to five public templates in this browser. Re-enter headers
            and bodies after reload. Replace placeholders in the benchmark
            editor before previewing.
          </p>
          {current ? (
            <>
              <div className="flex flex-wrap items-end gap-2">
                <label className="min-w-0 flex-1">
                  Collection
                  <select
                    className={field}
                    value={index}
                    onChange={(e) => show(Number(e.target.value))}
                  >
                    {collections.map((c, i) => (
                      <option key={i} value={i}>
                        {c.title}
                      </option>
                    ))}
                  </select>
                </label>
                <Button
                  variant="outline"
                  onClick={() => {
                    const name = window
                      .prompt("Collection name", current.title)
                      ?.trim();
                    if (name)
                      void perform("Renaming", () =>
                        update(
                          collections.map((c, i) =>
                            i === index
                              ? { ...c, title: name.slice(0, 80) }
                              : c,
                          ),
                        ),
                      );
                  }}
                >
                  Rename
                </Button>
                <Button
                  variant="outline"
                  onClick={() => {
                    if (window.confirm("Remove collection?")) {
                      void perform("Removing", async () => {
                        await update(collections.filter((_, i) => i !== index));
                        show(0);
                      });
                    }
                  }}
                >
                  Remove
                </Button>
              </div>
              <div className="grid gap-3 sm:grid-cols-[1fr_9rem]">
                <label>
                  Search endpoints
                  <input
                    className={field}
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                  />
                </label>
                <label>
                  Filter method
                  <select
                    className={field}
                    value={method}
                    onChange={(e) => setMethod(e.target.value)}
                  >
                    <option value="">All</option>
                    {[...new Set(current.items.map((o) => o.method))].map(
                      (m) => (
                        <option key={m}>{m}</option>
                      ),
                    )}
                  </select>
                </label>
              </div>
              <div className="max-h-80 divide-y overflow-auto">
                {current.items
                  .filter(
                    (o) =>
                      (!method || o.method === method) &&
                      (o.name + o.path + o.folder)
                        .toLowerCase()
                        .includes(search.toLowerCase()),
                  )
                  .map((o, i) => (
                    <button
                      aria-pressed={o === op}
                      className="flex w-full flex-wrap items-center gap-3 rounded p-3 text-left hover:bg-muted aria-pressed:bg-accent"
                      key={i}
                      onClick={() => select(o)}
                    >
                      <strong className="text-link">{o.method}</strong>
                      <span>
                        {o.folder}
                        {o.name}
                      </span>
                      <code>{o.path}</code>
                      <ArrowRight size={16} className="ml-auto" />
                    </button>
                  ))}
              </div>
              {op && (
                <div className="space-y-3 rounded border bg-muted p-4">
                  <strong>
                    {op.method} {op.path}
                  </strong>
                  <p>{describe(op)}</p>
                  <p>
                    {op.content_type} · Expected {op.expected}
                  </p>
                  {op.body && (
                    <pre className="max-h-40 overflow-auto rounded bg-card p-2 text-xs">
                      {op.body}
                    </pre>
                  )}
                  <label className="block">
                    Application base URL
                    <input
                      className={field}
                      autoComplete="off"
                      value={base}
                      onChange={(e) => {
                        setError("");
                        setBase(e.target.value);
                      }}
                    />
                  </label>
                  <label className="block">
                    Public workload ID
                    <input
                      className={field}
                      placeholder="orders-create-v1"
                      value={id}
                      onChange={(e) => setId(e.target.value)}
                    />
                  </label>
                  <p>
                    Use the same ID for comparable runs. Change it when routes,
                    inputs, or fixture semantics change. Never enter secrets
                    here.
                  </p>
                  <Button onClick={handoff}>Configure benchmark</Button>
                </div>
              )}
            </>
          ) : (
            <p>No collections yet. Preview a document above.</p>
          )}
        </section>
      </fieldset>
    </div>
  );
}
