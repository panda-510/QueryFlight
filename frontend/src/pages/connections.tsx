import { useUnloadWarning } from "@/lib/workspace";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { request } from "@/lib/sandbox-api";
import { Database, Plus } from "lucide-react";

import { read, save } from "@/lib/vault";
export type SavedProfile = Omit<
  typeof initial,
  "username" | "password" | "ca"
> & { verified: string };
const initial = {
  name: "",
  host: "",
  port: 5432,
  database: "",
  username: "",
  password: "",
  schemas: "public",
  sslmode: "verify-full",
  ca: "",
  connect_timeout: 3,
  allow_estimated_plans: false,
};
type Item = Omit<typeof initial, "password" | "ca"> & {
  key: string;
  custom_ca: boolean;
};
type List = {
  active: string;
  items: Item[];
  operator: boolean;
  generation: number;
};
const field =
  "mt-1 block w-full min-w-0 rounded border bg-background px-3 py-2 text-sm";
export function setupPost<T>(path: string, data: unknown) {
  return request<T>("/api/setup/" + path, {
    method: "POST",
    headers: { "X-QueryFlight": "1" },
    body: JSON.stringify(data),
  });
}
export function Connections({
  generation,
  refresh,
  disabled,
}: {
  generation?: number;
  refresh: () => Promise<void>;
  disabled: boolean;
}) {
  const [profiles, setProfiles] = useState(() =>
    read<SavedProfile[]>("profiles", []),
  );
  async function remember(items: SavedProfile[]) {
    await save("profiles", items);
    setProfiles(items);
  }
  const [list, setList] = useState<List>();
  const [reload, setReload] = useState(0);
  const [loadFailed, setLoadFailed] = useState(false);
  const ready = !!list && list.generation === generation && !loadFailed;
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(initial);
  useUnloadWarning(open && form !== initial);
  const [editing, setEditing] = useState<string>();
  const [ip, setIp] = useState("");
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    if (generation === undefined) return;
    const c = new AbortController();
    request<List>("/api/setup/connections", { signal: c.signal })
      .then((r) => {
        if (!c.signal.aborted) {
          setList(r);
          setLoadFailed(r.generation !== generation);
        }
      })
      .catch(() => {
        if (!c.signal.aborted) setLoadFailed(true);
      });
    return () => c.abort();
  }, [generation, reload]);
  function edit(item?: Item) {
    setEditing(item?.key);
    setForm(
      item
        ? {
            name: item.name,
            host: item.host,
            port: item.port,
            database: item.database,
            username: item.username,
            schemas: item.schemas,
            connect_timeout: item.connect_timeout,
            allow_estimated_plans: item.allow_estimated_plans,
            sslmode: item.sslmode,
            password: "",
            ca: "",
          }
        : initial,
    );
    setIp("");
    setConfirm(false);
    setMessage("");
    setError("");
    setOpen(true);
  }
  async function action(mode: string, key?: string) {
    if (!list || !ready || busy) return;
    setBusy(mode);
    setError("");
    setMessage("");
    try {
      if (mode === "Resolve") {
        const result = await setupPost<{ ip: string }>("resolve", {
          host: form.host,
          port: form.port,
        });
        setIp(result.ip);
        setConfirm(false);
        return;
      }
      if (
        mode === "remove" &&
        !window.confirm("Remove this profile and release its credentials?")
      )
        return;
      const updated =
        mode === "Testing"
          ? await setupPost<List>("connections", {
              ...form,
              ip,
              confirm,
              replace: editing,
              generation: list.generation,
            })
          : await setupPost<List>("connections/" + mode, {
              key,
              generation: list.generation,
              confirm: true,
            });
      const previous = list.items.find((i) => i.key === (editing ?? key));
      if (mode === "Testing") {
        const {
          name,
          host,
          port,
          database,
          schemas,
          sslmode,
          connect_timeout,
          allow_estimated_plans,
        } = form;
        await remember(
          [
            {
              name,
              host,
              port,
              database,
              schemas,
              sslmode,
              connect_timeout,
              allow_estimated_plans,
              verified: new Date().toISOString(),
            },
            ...profiles.filter(
              (p) => p.name !== name && p.name !== previous?.name,
            ),
          ].slice(0, 5),
        );
      } else if (mode === "remove")
        await remember(profiles.filter((p) => p.name !== previous?.name));
      setList(updated);
      setOpen(false);
      setForm(initial);
      setEditing(undefined);
      setConfirm(false);
      setIp("");
      await refresh();
      setMessage(
        mode === "Testing"
          ? "Verified at save. Connect or refresh below to inspect the current status."
          : mode === "remove"
            ? "Connection removed."
            : "Profile selected. Connect to inspect metadata.",
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Connection failed.");
      setConfirm(false);
    } finally {
      setBusy("");
    }
  }
  return (
    <section className="mt-6 space-y-4 rounded-lg border bg-card p-5 text-sm [overflow-wrap:anywhere]">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="flex items-center gap-2 text-lg font-semibold">
          <Database size={19} />
          PostgreSQL connections
        </h2>
        <Button
          onClick={() => edit()}
          disabled={disabled || !!busy || !ready || open}
        >
          <Plus />
          Connect database
        </Button>
      </div>
      <p className="text-muted-foreground">
        Up to five profiles per local process. Credentials stay in server memory
        until replacement, removal or shutdown. Disconnect closes the pool. Only
        connection details without credentials or certificates resume in this
        browser.{" "}
        <Link to="/lab" className="underline">
          Open Performance Lab
        </Link>
      </p>
      {loadFailed ? (
        <div role="alert">
          Connection list unavailable or out of date.{" "}
          <Button
            variant="outline"
            disabled={disabled || !!busy}
            onClick={() => {
              setLoadFailed(false);
              setList(undefined);
              setReload((n) => n + 1);
            }}
          >
            Retry connections
          </Button>
        </div>
      ) : (
        !ready &&
        generation !== undefined && (
          <p role="status" className="loading">
            Loading connections…
          </p>
        )
      )}
      <fieldset
        disabled={!!busy || disabled || !ready}
        className="min-w-0 space-y-3"
      >
        {ready &&
          profiles
            .filter((p) => !list?.items.some((i) => i.name === p.name))
            .map(({ verified, ...profile }) => (
              <div
                key={profile.name}
                className="flex flex-wrap items-center gap-2 rounded border p-3"
              >
                <span className="mr-auto">
                  {profile.name} · Disconnected · Verified{" "}
                  {new Date(verified).toLocaleString()} · Re-enter credentials
                  and any custom CA
                </span>
                <Button
                  disabled={open}
                  size="sm"
                  onClick={() => {
                    edit();
                    setForm({ ...initial, ...profile });
                  }}
                >
                  Reconnect {profile.name}
                </Button>
                <Button
                  disabled={open}
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    if (window.confirm("Forget this saved profile?"))
                      remember(profiles.filter((p) => p.name !== profile.name));
                  }}
                >
                  Forget {profile.name}
                </Button>
              </div>
            ))}
        {ready &&
          list?.items.map((item) => (
            <div
              key={item.key}
              className="flex flex-wrap items-center gap-2 rounded border p-3"
            >
              <span className="mr-auto">
                {item.name} · {item.host}:{item.port}{" "}
                {item.key === list.active ? "· Selected" : ""}
              </span>
              {item.key !== list.active && (
                <Button
                  variant="outline"
                  size="sm"
                  disabled={open}
                  onClick={() => action("select", item.key)}
                >
                  Select {item.name}
                </Button>
              )}
              <Button
                variant="outline"
                disabled={open}
                size="sm"
                onClick={() => edit(item)}
              >
                Edit {item.name}
              </Button>
              <Button
                size="sm"
                variant="ghost"
                disabled={open}
                onClick={() => action("remove", item.key)}
              >
                Remove {item.name}
              </Button>
            </div>
          ))}
        {ready && list?.operator && list.active !== "operator" && (
          <Button
            variant="outline"
            disabled={open}
            onClick={() => action("select", "operator")}
          >
            Select operator profile
          </Button>
        )}
        {open && (
          <div className="space-y-4 border-t pt-4">
            <p>
              Not tested · Enter credentials and inspect the destination before
              saving.
            </p>
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {(
                [
                  ["name", "Connection name"],
                  ["host", "Hostname"],
                  ["port", "Port"],
                  ["database", "Database name"],
                  ["username", "Database username"],
                  ["password", "Database password"],
                  ["schemas", "Permitted schemas"],
                  ["connect_timeout", "Connect timeout (s)"],
                ] as const
              ).map(([k, label]) => (
                <label key={k}>
                  {label}
                  <input
                    autoComplete={k === "password" ? "new-password" : "off"}
                    className={field}
                    type={
                      k === "password"
                        ? "password"
                        : typeof initial[k] === "number"
                          ? "number"
                          : "text"
                    }
                    value={form[k]}
                    onChange={(e) => {
                      setForm({
                        ...form,
                        [k]:
                          typeof initial[k] === "number"
                            ? Number(e.target.value)
                            : e.target.value,
                      });
                      setConfirm(false);
                      setError("");
                      if (["host", "port"].includes(k)) setIp("");
                    }}
                  />
                </label>
              ))}
              <label>
                TLS mode
                <select
                  className={field}
                  value={form.sslmode}
                  onChange={(e) => {
                    setForm({ ...form, sslmode: e.target.value, ca: "" });
                    setConfirm(false);
                  }}
                >
                  <option value="verify-full">
                    Verify certificate and hostname
                  </option>
                  <option value="disable">Disabled · loopback only</option>
                </select>
              </label>
            </div>
            {form.sslmode === "verify-full" && (
              <label className="block">
                Trusted CA certificate (PEM, optional)
                <textarea
                  className={field}
                  rows={2}
                  placeholder="System trust by default. Re-enter custom CA on edit."
                  value={form.ca}
                  onChange={(e) => {
                    setForm({ ...form, ca: e.target.value });
                    setConfirm(false);
                  }}
                />
              </label>
            )}
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.allow_estimated_plans}
                onChange={(e) => {
                  setForm({ ...form, allow_estimated_plans: e.target.checked });
                  setConfirm(false);
                }}
              />
              Allow restricted estimated plans
            </label>
            <p className="text-muted-foreground">
              Use a dedicated read-only development login. Catalog inspection
              consumes resources. Docker localhost points to the container. Use
              host.docker.internal on Docker Desktop. Enter credentials again on
              edit.
            </p>
            <Button
              variant="outline"
              disabled={!form.host}
              onClick={() => action("Resolve")}
            >
              Inspect destination
            </Button>
            {ip && (
              <label className="flex items-start gap-2">
                <input
                  type="checkbox"
                  checked={confirm}
                  onChange={(e) => setConfirm(e.target.checked)}
                />
                I authorize {form.host}:{form.port} at {ip} for read-only
                inspection. Saving closes the current connection.
              </label>
            )}
            <div className="flex flex-wrap gap-2">
              <Button
                disabled={
                  !ip ||
                  !confirm ||
                  !form.password ||
                  !form.username ||
                  !form.name ||
                  !form.database
                }
                onClick={() => action("Testing")}
              >
                Test and save
              </Button>
              <Button
                variant="ghost"
                onClick={() => {
                  setOpen(false);
                  setForm(initial);
                }}
              >
                Cancel
              </Button>
            </div>
          </div>
        )}
      </fieldset>
      {open && !confirm && (
        <p className="text-muted-foreground">
          Complete the required fields, inspect the destination and confirm its
          address to save.
        </p>
      )}
      {busy && <p role="status">{busy}…</p>}
      {message && (
        <p role="status" className="text-success">
          {message}
        </p>
      )}
      {error && (
        <p role="alert" className="text-destructive">
          Failed · {error}
        </p>
      )}
    </section>
  );
}
