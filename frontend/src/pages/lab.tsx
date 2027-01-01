import { Dataset } from "./dataset";
import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, Check, Database, LoaderCircle, Trash2 } from "lucide-react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import {
  createSandbox,
  deleteSandbox,
  getSandboxSources,
  getSandboxStatus,
  getSourceTables,
  inspectSandbox,
  previewSandbox,
  type CompatibilityReport,
  type SandboxDetail,
  type SandboxSource,
  type SandboxStatus,
  type SourceTable,
} from "@/lib/sandbox-api";

export function PerformanceLab() {
  const [sources, setSources] = useState<SandboxSource[]>([]);
  const [status, setStatus] = useState<SandboxStatus | null>(null);
  const [source, setSource] = useState("managed_demo");
  const [schema, setSchema] = useState("public");
  const [tables, setTables] = useState<SourceTable[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [report, setReport] = useState<CompatibilityReport | null>(null);
  const [detail, setDetail] = useState<SandboxDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [tableLoading, setTableLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const availableSource = sources.find((item) => item.id === source);
  const readyToCreate = Boolean(
    report?.can_create &&
      status?.available &&
      (status.state === "not_created" || status.state === "deleted"),
  );
  const selectedTables = useMemo(() => tables.filter((table) => selected.includes(table.name)), [tables, selected]);

  useEffect(() => {
    const controller = new AbortController();
    void Promise.all([getSandboxSources(controller.signal), getSandboxStatus(controller.signal)])
      .then(async ([sourceResponse, statusResponse]) => {
        setSources(sourceResponse.items);
        setStatus(statusResponse);
        if (statusResponse.state === "ready" && statusResponse.sandbox_id) {
          setDetail(await inspectSandbox(statusResponse.sandbox_id, controller.signal));
        }
      })
      .catch((reason: unknown) => {
        if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : "Could not load sandbox status.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!availableSource?.ready) return;
    const controller = new AbortController();
    void Promise.resolve()
      .then(() => {
        if (!controller.signal.aborted) setTableLoading(true);
        return getSourceTables(source, schema, availableSource?.generation, controller.signal);
      })
      .then((response) => {if (!controller.signal.aborted) setTables(response.items)})
      .catch((reason: unknown) => {
        if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : "Could not inspect source tables.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setTableLoading(false);
      });
    return () => controller.abort();
  }, [source, schema, availableSource?.ready, availableSource?.generation]);

  const body = () => ({ source, schema, tables: selected, generation: availableSource?.generation });

  async function preview() {
    setBusy(true);
    setError("");
    setNotice("");
    setReport(null);
    try {
      const result = await previewSandbox(body());
      setReport(result);
      setNotice(result.can_create ? "Compatibility preview is ready." : "Resolve or exclude unsupported tables and dependencies before creation.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Compatibility preview failed.");
    } finally {
      setBusy(false);
    }
  }

  async function create() {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await createSandbox(body());
      setStatus(result);
      if (result.sandbox_id) setDetail(await inspectSandbox(result.sandbox_id));
      setNotice("Sandbox schema was recreated and verified. No source records were copied.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Sandbox creation failed.");
      try { setStatus(await getSandboxStatus()); } catch { /* retain the last known lifecycle state */ }
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!status?.sandbox_id) return;
    const identity = status.sandbox_id;
    if (!window.confirm(`Delete only QueryFlight sandbox ${identity}? The source database will not be touched.`)) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await deleteSandbox(identity);
      setStatus(result);
      setDetail(null);
      setNotice("The identified QueryFlight sandbox was deleted.");
      setReport(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Sandbox deletion failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="min-w-0 text-sm">
      <header className="mb-7">
        <p className="mb-2 text-xs font-semibold uppercase tracking-widest text-muted-foreground">Isolated PostgreSQL sandbox</p>
        <h1 className="mt-1 text-3xl font-semibold tracking-tight">Performance Lab</h1>
        <p className="mt-2 max-w-3xl text-sm leading-6 text-muted-foreground">
          Recreate a supported schema in a separate disposable PostgreSQL database. Only catalog structure is read from the source; source records are never copied.
        </p>
      </header>

      {error && <div role="alert" className="mb-4 rounded-md border border-destructive/40 bg-destructive/5 p-4 text-sm">{error}</div>}
      {notice && <div role="status" className="mb-4 rounded-md border border-primary/30 bg-primary/5 p-4 text-sm">{notice}</div>}

      <div className="grid gap-4 lg:grid-cols-2">
        <section className="rounded-lg border bg-card p-5" aria-labelledby="source-heading">
          <div className="flex items-center gap-2"><Database size={17} aria-hidden="true" /><h2 id="source-heading" className="font-semibold">Source · read-only metadata</h2></div>
          <label htmlFor="sandbox-source" className="mt-4 block text-sm font-medium">Source context</label>
          <select id="sandbox-source" className="mt-1 w-full rounded-md border bg-background p-2" value={source} onChange={(event) => { const next = sources.find((item) => item.id === event.target.value); setSource(event.target.value); if (next) setSchema(Array.isArray(next.schema) ? next.schema[0] : next.schema); setTables([]); setSelected([]); setReport(null); setTableLoading(true); setError(""); }} disabled={busy || loading}>
            {sources.map((item) => <option key={item.id} value={item.id} disabled={!item.ready}>{item.name}{item.ready ? "" : " · connect first"}</option>)}
          </select>
          {source === "external" && !availableSource?.ready && <p className="mt-2 text-sm text-muted-foreground">Connect the configured read-only source in <Link className="text-link underline" to="/database">Database Explorer</Link>.</p>}
          {availableSource?.ready && <>
            <label htmlFor="sandbox-schema" className="mt-4 block text-sm font-medium">Permitted schema</label>
            <select id="sandbox-schema" className="mt-1 w-full rounded-md border bg-background p-2" value={schema} onChange={(event) => { setSchema(event.target.value); setTables([]); setSelected([]); setReport(null); setTableLoading(true); setError(""); }} disabled={busy}>
              {(Array.isArray(availableSource.schema) ? availableSource.schema : [availableSource.schema]).map((item) => <option key={item}>{item}</option>)}
            </select>
            <div className="mt-4 flex items-center justify-between gap-3">
              <h3 className="text-sm font-medium">Tables · choose at most 20</h3>
              {tableLoading && <span className="flex items-center gap-2 text-xs text-muted-foreground"><LoaderCircle className="animate-spin" size={14} />Reading catalog</span>}
            </div>
            {loading ? <p className="loading mt-3 text-sm text-muted-foreground">Loading source contexts…</p> : (
              <ul className="mt-2 max-h-64 space-y-1 overflow-auto rounded-md border p-2" aria-label="Source tables">
                {tables.map((table) => <li key={table.name} className="flex items-start gap-2 rounded p-2 hover:bg-muted/50">
                  <input type="checkbox" id={`table-${table.name}`} checked={selected.includes(table.name)} disabled={!table.selectable || busy || (!selected.includes(table.name) && selected.length >= 20)} onChange={(event) => { setSelected((items) => event.target.checked ? [...items, table.name] : items.filter((item) => item !== table.name)); setReport(null); }} />
                  <label htmlFor={`table-${table.name}`} className="min-w-0 flex-1 break-all text-sm">{table.name}<span className="ml-2 text-xs text-muted-foreground">{table.relation_type}{table.estimated_rows === null ? " · estimate unavailable" : ` · ~${table.estimated_rows} rows (catalog estimate)`}</span></label>
                </li>)}
                {!tables.length && !tableLoading && <li className="p-3 text-sm text-muted-foreground">No visible relations in this schema.</li>}
              </ul>
            )}
            {selectedTables.some((table) => !table.selectable) && <p className="mt-2 text-xs text-warning">Views, partitions and foreign tables are not selectable for recreation.</p>}
            <p className="mt-3 text-xs leading-5 text-muted-foreground">Source connections use read-only transactions. Catalog estimates are not measured row counts.</p>
          </>}
        </section>

        <section className="rounded-lg border bg-card p-5" aria-labelledby="sandbox-heading">
          <div className="flex items-center gap-2"><Database size={17} aria-hidden="true" /><h2 id="sandbox-heading" className="font-semibold">Experiment database · disposable</h2></div>
          {loading ? <p className="mt-4 flex items-center gap-2 text-sm text-muted-foreground"><LoaderCircle className="animate-spin" size={16} />Checking managed sandbox service…</p> : <>
            <p className="mt-3 text-sm">Status: <span className="font-medium" data-testid="sandbox-state">{status?.state ?? "unknown"}</span></p>
            <p className="mt-1 break-all font-mono text-xs text-muted-foreground">{status?.sandbox_id ? `Sandbox ID ${status.sandbox_id}` : "No sandbox has been created."}</p>
            <p className="mt-1 text-xs text-muted-foreground">Dedicated internal PostgreSQL service · separate credentials and storage · source is never a DDL destination.</p>
            {status?.state === "failed" && status.error && <p className="mt-3 flex gap-2 text-sm text-destructive"><AlertTriangle size={16} />{status.error}</p>}
            {detail && <div className="mt-4 space-y-3" aria-label="Verified sandbox metadata">
              <p className="break-all text-sm">Database <span className="font-mono">{detail.database}</span> · copied tables: {detail.tables.length} · supported indexes: {detail.tables.reduce((n, table) => n + table.indexes.length, 0)}</p>
              {detail.tables.map((table) => <details key={table.name} className="rounded-md border p-3">
                <summary className="cursor-pointer font-medium">{table.schema}.{table.name} · {table.columns.length} columns · {table.constraints.length} constraints · {table.indexes.length} indexes</summary>
                <ul className="mt-3 divide-y text-sm">{table.columns.map((column) => <li key={column.name} className="flex flex-wrap justify-between gap-2 py-2"><span className="break-all font-mono">{column.name}</span><span className="text-muted-foreground">{column.data_type}{column.nullable ? " · nullable" : " · required"}{column.identity ? " · identity" : ""}</span></li>)}</ul>
                <p className="mt-2 text-xs text-muted-foreground">Constraints: {table.constraints.map((item) => `${item.name} (${item.kind})`).join(", ") || "none"}</p>
                <p className="mt-1 break-all text-xs text-muted-foreground">Indexes: {table.indexes.map((item) => item.name).join(", ") || "none"}</p>
              </details>)}
              <p className="flex items-center gap-2 text-xs text-success"><Check size={14} />Catalog structure verified · every recreated application table started with zero records.</p>
            </div>}
            <div className="mt-5 flex flex-wrap gap-2">
              {!busy && !report && <p className="w-full text-xs text-muted-foreground">{selected.length ? "Preview compatibility before creating a sandbox." : "Select tables from a ready source to enable preview."}</p>}
              <Button variant="outline" onClick={() => void preview()} disabled={busy || tableLoading || !availableSource?.ready || selected.length === 0}>
                {busy && !report ? "Checking…" : "Preview compatibility"}
              </Button>
              <Button onClick={() => void create()} disabled={busy || !readyToCreate}>{busy && report?.can_create ? "Creating and verifying…" : "Create isolated sandbox"}</Button>
              {status?.sandbox_id && status.state !== "deleted" && <Button variant="outline" onClick={() => void remove()} disabled={busy || status.state === "creating" || status.state === "deleting"}><Trash2 size={16} />Delete this sandbox</Button>}
            </div>
          </>}
        </section>
      </div>

      {report && <section className="mt-5 rounded-lg border bg-card p-5" aria-labelledby="compatibility-heading">
        <h2 id="compatibility-heading" className="font-semibold">Compatibility preview · {report.can_create ? "supported subset ready" : "selection requires changes"}</h2>
        <p className="mt-2 text-sm text-muted-foreground">Source: {report.source} · schema {report.schema} · {report.supported_tables.length}/{report.selected_tables.length} supported tables · {report.constraints} constraints · {report.indexes} indexes · {report.schema_bytes.toLocaleString()} schema bytes</p>
        {report.unsupported.length > 0 && <ul className="mt-3 space-y-2">{report.unsupported.map((issue, index) => <li key={`${issue.table}-${issue.object}-${index}`} className="rounded-md border border-warning/30 p-3 text-sm"><p className="font-medium">{issue.table} · {issue.object}</p><p className="mt-1">{issue.reason}</p><p className="mt-1 text-xs text-muted-foreground">Action: {issue.object.startsWith("default ") ? "Leave source defaults unchanged. Exclude this table or use a separate test schema." : issue.action}</p></li>)}</ul>}
        {report.missing_dependencies.length > 0 && <div className="mt-3 rounded-md border border-warning/30 p-3 text-sm"><p className="font-medium">Foreign-key dependencies must be selected explicitly</p><p className="mt-1 break-all">{report.missing_dependencies.join(", ")}</p><p className="mt-1 text-xs text-muted-foreground">Select each permitted dependency in this schema and preview again. Cross-schema dependencies are not supported in this milestone.</p></div>}
        <ul className="mt-3 list-inside list-disc text-xs leading-5 text-muted-foreground">{report.limitations.map((item) => <li key={item}>{item}</li>)}</ul>
      </section>}

      {detail && status?.state === "ready" && <Dataset key={detail.sandbox_id} detail={detail} />}
    </div>
  );
}
