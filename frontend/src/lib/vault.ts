// Origin-local cache, never an authority for network access. Only public projections
// belong here. A same-origin script can also use the device key.
const cache = new Map<string, unknown>();
const encoder = new TextEncoder();
let db: IDBDatabase;
let key: CryptoKey;
let queue = Promise.resolve();
export let warning = "";
function failed() {
  warning =
    "Local workspace storage unavailable or damaged. Export results before leaving. Open Settings for recovery.";
  window.dispatchEvent(new Event("workspace-error"));
}
function result<T>(request: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}
function store() {
  return db.transaction("records", "readwrite").objectStore("records");
}
function committed(tx: IDBTransaction) {
  return new Promise<void>((resolve, reject) => {
    tx.oncomplete = () => resolve();
    tx.onabort = () => reject(tx.error);
  });
}
export async function openWorkspace() {
  try {
    const req = indexedDB.open("queryflight", 1);
    req.onupgradeneeded = () => req.result.createObjectStore("records");
    db = await result(req);
    db.onversionchange = () => db.close();
    const candidate = await crypto.subtle.generateKey(
      { name: "AES-GCM", length: 256 },
      false,
      ["encrypt", "decrypt"],
    );
    const records = store();
    key = await result(records.get("key"));
    const names = await result(records.getAllKeys());
    if (!key) {
      if (names.length) throw Error();
      key = candidate;
      await result(records.add(key, "key"));
    }
    for (const name of names) {
      if (typeof name !== "string" || name === "key") continue;
      try {
        const { iv, data } = await result(store().get(name));
        const bytes = await crypto.subtle.decrypt(
          { name: "AES-GCM", iv, additionalData: encoder.encode(name) },
          key,
          data,
        );
        cache.set(name, JSON.parse(new TextDecoder().decode(bytes)));
      } catch {
        failed();
      }
    }
  } catch {
    failed();
  }
}
export function read<T>(name: string, fallback: T): T {
  return (cache.get(name) as T | undefined) ?? fallback;
}
export function save(name: string, value: unknown) {
  if (value === undefined) cache.delete(name);
  else cache.set(name, value);
  queue = queue
    .then(async () => {
      if (value === undefined)
        return committed(store().delete(name).transaction!);
      const iv = crypto.getRandomValues(new Uint8Array(12));
      const data = await crypto.subtle.encrypt(
        { name: "AES-GCM", iv, additionalData: encoder.encode(name) },
        key,
        encoder.encode(JSON.stringify(value)),
      );
      await committed(store().put({ iv, data }, name).transaction!);
    })
    .catch(failed);
  return queue;
}
export async function clearWorkspace() {
  await queue;
  try {
    await committed(store().clear().transaction!);
    for (const storage of [localStorage, sessionStorage])
      for (const name of Object.keys(storage))
        if (name.startsWith("qf.")) storage.removeItem(name);
    location.replace("/settings");
  } catch {
    failed();
  }
}
