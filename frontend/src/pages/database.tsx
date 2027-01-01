import { Connections } from "./connections";
import { drafts } from "@/lib/workspace";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Database, RefreshCw, ShieldCheck, Unplug } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  connectDatabase,
  disconnectDatabase,
  getDatabaseStatus,
  getSchemas,
  getTableDetails,
  getTables,
  verifyDatabase,
  type ProfileStatus,
  type SchemaItem,
  type TableDetails,
  type TableItem,
} from "@/lib/database-api";

function formatBytes(value: number) {
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / (1024 * 1024)).toFixed(1)} MB`;
}

export function DatabaseExplorer() {
  const [status, setStatus] = useState<ProfileStatus | null>(null);
  const [schemas, setSchemas] = useState<SchemaItem[]>([]);
  const [schema, setSchema] = useState("");
  const [tables, setTables] = useState<TableItem[]>([]);
  const [offset, setOffset] = useState(0);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<TableDetails | null>(null);
  const [busy, setBusy] = useState<"load" | "verify" | "connect" | "disconnect" | null>("load");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const requestGeneration = useRef(0);
  const detailGeneration = useRef(0);
  const [detailLoading, setDetailLoading] = useState(false);
  const [listingTruncated, setListingTruncated] = useState(false);

  const refresh = useCallback(async (signal?: AbortSignal) => {
    const current = ++requestGeneration.current;
    const next = await getDatabaseStatus(signal);
    if (current !== requestGeneration.current || signal?.aborted) return;
    detailGeneration.current += 1;
    setSelected(null);
    setDetailLoading(false);
    setTables([]);
    setSchemas([]);
    setStatus(next);
    if (!next.connected) {
      detailGeneration.current += 1;
      setSchemas([]);
      setTables([]);
      setSelected(null);
      setListingTruncated(false);
      setSchema("");
      return;
    }
    const result = await getSchemas(next.generation, signal);
    if (current !== requestGeneration.current || signal?.aborted) return;
    if (result.generation !== next.generation) {
      setError("The active database changed. Refresh the explorer.");
      return;
    }
    setSchemas(result.items);
    const nextSchema = result.items.some((item) => item.name === schema)
      ? schema
      : (result.items[0]?.name ?? "");
    setSchema(nextSchema);
    if (nextSchema) {
      const page = await getTables(nextSchema, next.generation, offset, signal);
      if (current !== requestGeneration.current || signal?.aborted) return;
      if (page.generation !== result.generation) {
        setError("The active database changed. Refresh the explorer.");
        return;
      }
      setTables(page.items);
      setTotal(page.total);
      setListingTruncated(page.truncated);
    } else {
      setTables([]);
      setTotal(0);
      setSelected(null);
    }
  }, [offset, schema]);
  useEffect(() => {
    const controller = new AbortController();
    void getDatabaseStatus(controller.signal)
      .then(async (next) => {
        if (controller.signal.aborted) return;
        setStatus(next);
        if (!next.connected) return;
        const result = await getSchemas(next.generation, controller.signal);
        if (controller.signal.aborted) return;
        if (result.generation !== next.generation) {
          setError("The active database changed. Refresh the explorer.");
          return;
        }
        setSchemas(result.items);
        const saved = drafts.database;
        const restore = saved.generation === next.generation && result.items.some(item => item.name === saved.schema);
        const firstSchema = restore ? saved.schema : result.items[0]?.name ?? "";
        const start = restore ? saved.offset : 0;
        setOffset(start);
        setSearch(restore ? saved.search : "");
        setSchema(firstSchema);
        if (firstSchema) {
          const page = await getTables(firstSchema, next.generation, start, controller.signal);
          if (controller.signal.aborted) return;
          if (page.generation !== result.generation) {
            setError("The active database changed. Refresh the explorer.");
            return;
          }
          setTables(page.items);
          setTotal(page.total);
          setListingTruncated(page.truncated);
        }
      })
      .catch((cause: unknown) => {
        if (!controller.signal.aborted)
          setError(cause instanceof Error ? cause.message : "Database status is unavailable.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setBusy(null);
      });
    return () => {
      controller.abort();
      requestGeneration.current += 1;
    };
  }, []);

  useEffect(() => {
    if (!busy && status?.connected && schema)
      drafts.database = {generation: status.generation, schema, offset, search};
  }, [busy, status, schema, offset, search]);

  const visibleTables = useMemo(
    () => tables.filter((item) => item.name.toLowerCase().includes(search.toLowerCase())),
    [tables, search],
  );

  async function runAction(action: "verify" | "connect" | "disconnect") {
    setBusy(action);
    setError(null);
    setNotice("");
    try {
      if (action === "verify") {
        const result = await verifyDatabase(status?.generation);
        setNotice(`Verified ${result.profile} · PostgreSQL ${result.postgres_version}`);
      } else if (action === "connect") {
        const result = await connectDatabase(status?.profile ?? "", status?.generation);
        setStatus(result);
        setNotice("Connected with read-only access.");
      } else {
        const result = await disconnectDatabase(status?.generation);
        detailGeneration.current += 1;
        setStatus(result);
        setSchemas([]);
        setTables([]);
        setSelected(null);
        setNotice("Disconnected from the external profile.");
      }
      if (action !== "disconnect") await refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The database action failed.");
    } finally {
      setBusy(null);
    }
  }

  async function selectSchema(value: string) {
    if (!status?.connected) return;
    const current = ++detailGeneration.current;
    setSchema(value);
    setTables([]);
    setTotal(0);
    setOffset(0);
    setListingTruncated(false);
    setSelected(null);
    setSearch("");
    if (!value) return;
    try {
      const page = await getTables(value, status.generation, 0);
      if (current !== detailGeneration.current) return;
      if (page.generation !== status?.generation) {
        setError("The active database changed. Refresh the explorer.");
        return;
      }
      setTables(page.items);
      setTotal(page.total);
      setListingTruncated(page.truncated);
    } catch (cause) {
      if (current === detailGeneration.current)
        setError(cause instanceof Error ? cause.message : "Table metadata is unavailable.");
    }
  }

  async function pageTo(next: number) {
    if (!status?.connected) return;
    const current = ++detailGeneration.current;
    setListingTruncated(false);
    setSelected(null);
    try {
      const page = await getTables(schema, status.generation, next);
      if (current !== detailGeneration.current) return;
      if (page.generation !== status?.generation) {
        setError("The active database changed. Refresh the explorer.");
        return;
      }
      setOffset(next);
      setTables(page.items);
      setTotal(page.total);
      setListingTruncated(page.truncated);
    } catch (cause) {
      if (current === detailGeneration.current)
        setError(cause instanceof Error ? cause.message : "Table metadata is unavailable.");
    }
  }

  async function selectTable(item: TableItem) {
    if (!status?.connected) return;
    const current = ++detailGeneration.current;
    setSelected(null);
    setError(null);
    setDetailLoading(true);
    try {
      const detail = await getTableDetails(item.schema, item.name, status.generation);
      if (current !== detailGeneration.current) return;
      if (detail.generation !== status?.generation) {
        setError("The active database changed. Refresh the explorer.");
        return;
      }
      setSelected(detail.table);
    } catch (cause) {
      if (current === detailGeneration.current)
        setError(cause instanceof Error ? cause.message : "Table details are unavailable.");
    } finally {
      if (current === detailGeneration.current) setDetailLoading(false);
    }
  }

  return (
    <div className="min-w-0">
      <p className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-muted-foreground">
        <Database size={15} aria-hidden="true" /> Database-only mode
      </p>
      <h1 className="text-3xl font-semibold tracking-tight">Database Explorer</h1>
      <p className="mt-3 max-w-3xl text-sm leading-6 text-muted-foreground">
        Inspect actual PostgreSQL catalogs and analyze SQL without modifying the
        target application. This mode does not provide HTTP-to-SQL attribution or
        runtime N+1 detection.
      </p>

      <Connections generation={status?.generation} disabled={!!busy} refresh={async()=>{setNotice("");setError(null);setSelected(null);setSearch("");setOffset(0);await refresh()}} />
      <section className="mt-6 rounded-lg border bg-card p-5" aria-labelledby="connection-title">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <h2 id="connection-title" className="font-semibold">Configured development profile</h2>
            {status?.configured ? (
              <dl className="mt-3 grid gap-3 text-sm sm:grid-cols-3">
                <div><dt className="text-xs text-muted-foreground">Profile</dt><dd className="break-words">{status.profile}</dd></div>
                <div><dt className="text-xs text-muted-foreground">Database</dt><dd className="break-all font-mono">{status.database}</dd></div>
                <div><dt className="text-xs text-muted-foreground">PostgreSQL</dt><dd>{status.postgres_version ?? "Not verified"}</dd></div>
              </dl>
            ) : status ? (
              <p className="mt-2 text-sm text-muted-foreground">
                Credentials required. Add a development connection above.
              </p>
            ) : null}
            {status?.configured && !status.connected && <p className="mt-2 text-sm">Disconnected</p>}
            {status?.connected && (
              <p className="mt-3 flex items-center gap-2 text-sm text-success" role="status">
                <ShieldCheck size={16} aria-hidden="true" /> Connected · read-only · generation {status.generation}
              </p>
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" onClick={() => void runAction("verify")} disabled={!status?.configured || busy !== null}>
              {busy === "verify" ? "Verifying…" : "Test connection"}
            </Button>
            {!status?.connected ? (
              <Button onClick={() => void runAction("connect")} disabled={!status?.configured || busy !== null}>
                {busy === "connect" ? "Connecting…" : "Connect"}
              </Button>
            ) : (
              <Button variant="outline" onClick={() => void runAction("disconnect")} disabled={busy !== null}>
                <Unplug size={15} aria-hidden="true" /> Disconnect
              </Button>
            )}
            <Button variant="ghost" onClick={() => { setNotice(""); setError(null); setBusy("load"); void refresh().catch(() => setError("Refresh failed. Check the active profile.")).finally(() => setBusy(null)); }} disabled={busy !== null} aria-label="Refresh database status">
              <RefreshCw size={15} aria-hidden="true" /> Refresh
            </Button>
          </div>
        </div>
        {busy === "load" && <p role="status" className="loading mt-4 text-sm text-muted-foreground">Loading configured database status…</p>}
        {error && <p role="alert" className="mt-4 text-sm text-destructive">{error}</p>}
        {notice && <p role="status" className="mt-4 text-sm text-success">{notice}</p>}
        <p className="mt-4 border-t pt-4 text-xs leading-5 text-muted-foreground">
          The managed synthetic demo remains separate and available on SQL Analyzer. Database-only mode never reads application records and requires no target source-code changes.
        </p>
      </section>

      {status?.connected && (
        <div className="mt-6 grid min-w-0 gap-5 xl:grid-cols-[minmax(15rem,0.8fr)_minmax(0,1.5fr)]">
          <section className="min-w-0 rounded-lg border bg-card" aria-labelledby="schema-title">
            <div className="border-b p-5">
              <h2 id="schema-title" className="font-semibold">Permitted schemas</h2>
              <label className="mt-4 block text-xs font-medium" htmlFor="database-schema">Schema</label>
              <select id="database-schema" value={schema} onChange={(event) => void selectSchema(event.target.value)} className="mt-2 w-full rounded-md border bg-background p-2 text-sm">
                {schemas.map((item) => <option key={item.name} value={item.name}>{item.name} · {item.table_count} relations</option>)}
              </select>
              <label className="mt-4 block text-xs font-medium" htmlFor="table-search">Filter current page</label>
              <input id="table-search" value={search} onChange={(event) => setSearch(event.target.value)} className="mt-2 w-full rounded-md border bg-background p-2 text-sm" placeholder="Table name" />
            </div>
            <ul className="max-h-[32rem] divide-y overflow-auto" aria-label="Permitted tables">
              {visibleTables.map((item) => (
                <li key={`${item.schema}.${item.name}`}>
                  <button type="button" onClick={() => void selectTable(item)} className="w-full min-w-0 p-4 text-left hover:bg-muted focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary" aria-label={`Inspect ${item.schema}.${item.name}`}>
                    <span className="block break-all font-mono text-sm">{item.name}</span>
                    <span className="mt-1 block text-xs text-muted-foreground">{item.relation_type} · {item.column_count} columns · estimated {item.estimated_rows ?? "unavailable"} rows</span>
                  </button>
                </li>
              ))}
              {visibleTables.length === 0 && <li className="p-5 text-sm text-muted-foreground">No tables match this page filter.</li>}
            </ul>
            <div className="flex items-center justify-between border-t p-4 text-xs">
              <span>{total ? `${offset + 1}–${Math.min(offset + 25, total)} of ${total}` : "No relations"}</span>
              <div className="flex gap-2">
                <Button variant="outline" size="sm" disabled={offset === 0} onClick={() => void pageTo(Math.max(0, offset - 25))}>Previous</Button>
                <Button variant="outline" size="sm" disabled={offset >= 10000 || offset + 25 >= total} onClick={() => void pageTo(offset + 25)}>Next</Button>
              </div>
            </div>
            {listingTruncated && <p className="border-t px-4 py-3 text-xs text-muted-foreground">This schema exceeds the 10,000 relation pagination limit; later relations are not shown.</p>}
          </section>

          <section className="min-w-0 rounded-lg border bg-card" aria-labelledby="table-detail-title">
            {!selected ? (
              <div className="p-8 text-center">
                <h2 id="table-detail-title" className="font-semibold">Select a table</h2>
                <p className="mt-2 text-sm text-muted-foreground">{detailLoading ? "Loading selected table metadata…" : "Column, constraint and index details load only after selection. No application rows are retrieved."}</p>
              </div>
            ) : (
              <div className="min-w-0">
                <div className="border-b p-5">
                  <h2 id="table-detail-title" className="break-all font-mono text-lg font-semibold">{selected.schema}.{selected.name}</h2>
                  <p className="mt-2 text-sm text-muted-foreground">{selected.relation_type} · estimated {selected.estimated_rows ?? "unavailable"} rows · {formatBytes(selected.size_bytes)}</p>
                  <p className="mt-1 text-xs text-muted-foreground">Catalog statistics are estimates. No table records were read.</p>
                  {selected.metadata_limited && <p className="mt-2 text-xs text-muted-foreground">Some table metadata exceeded the display limit and is omitted.</p>}
                </div>
                <div className="max-h-[55rem] space-y-6 overflow-auto p-5">
                  <div>
                    <h3 className="font-semibold">Columns · {selected.columns.length}</h3>
                    <div className="mt-3 overflow-x-auto rounded-md border">
                      <table className="w-full min-w-[34rem] text-left text-xs">
                        <thead className="bg-muted"><tr>{["Name", "Type", "Null", "Default", "Keys"].map((label) => <th key={label} className="p-2">{label}</th>)}</tr></thead>
                        <tbody className="divide-y">{selected.columns.map((column) => <tr key={column.name}><td className="break-all p-2 font-mono">{column.name}</td><td className="break-all p-2">{column.data_type}</td><td className="p-2">{column.nullable ? "Yes" : "No"}</td><td className="p-2">{column.has_default ? "Present" : "None"}</td><td className="p-2">{[column.primary_key && "PK", column.foreign_key && "FK"].filter(Boolean).join(" · ") || "—"}</td></tr>)}</tbody>
                      </table>
                    </div>
                  </div>
                  <div>
                    <h3 className="font-semibold">Constraints · {selected.constraints.length}</h3>
                    {selected.constraints.length ? <ul className="mt-3 divide-y rounded-md border">{selected.constraints.map((item) => <li key={item.name} className="break-all p-3 text-sm"><span className="font-medium">{item.kind}</span> · <span className="font-mono">{item.columns.join(", ")}</span>{item.referenced_table && <span className="text-muted-foreground"> → {item.referenced_schema}.{item.referenced_table} ({item.referenced_columns.join(", ")})</span>}</li>)}</ul> : <p className="mt-2 text-sm text-muted-foreground">No visible primary, foreign-key or unique constraints.</p>}
                  </div>
                  <div>
                    <h3 className="font-semibold">Indexes · {selected.indexes.length}</h3>
                    {selected.indexes.length ? <ul className="mt-3 divide-y rounded-md border">{selected.indexes.map((item) => <li key={item.name} className="break-all p-3"><p className="font-mono text-sm">{item.name}</p><p className="mt-1 text-xs text-muted-foreground">{item.access_method} · {item.columns.join(" → ") || "expression (details withheld)"} · {item.unique ? "unique" : "non-unique"}{item.primary ? " · primary" : ""}{item.partial ? " · partial" : ""}{item.valid ? " · valid" : " · invalid"}</p></li>)}</ul> : <p className="mt-2 text-sm text-muted-foreground">No indexes are visible.</p>}
                  </div>
                </div>
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
