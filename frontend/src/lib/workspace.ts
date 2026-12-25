import { useEffect } from "react";

// Free text may contain credentials. Keep it in this JS document only.
export const drafts = {
  sql: "",
  experiment: "",
  scale: "",
  endpoint: {
    name: "Manual endpoint",
    id: "manual",
    url: "",
    method: "GET",
    kind: "none",
    environment: "local",
    content_type: "application/json",
    expected: "200",
  },
  database: { generation: -1, schema: "", offset: 0, search: "" },
  traces: { endpoint: "", method: "", status: "", offset: 0 },
};

export function readSetting(key: string, pattern: RegExp, fallback = "") {
  try {
    const value = sessionStorage.getItem("qf." + key);
    if (value !== null && pattern.test(value)) return value;
  } catch {
    /* Storage can be unavailable in private windows. */
  }
  return fallback;
}

export function saveSetting(key: string, value: string) {
  try {
    if (value) sessionStorage.setItem("qf." + key, value);
    else sessionStorage.removeItem("qf." + key);
  } catch {
    /* Navigation still works in memory. */
  }
}

export function useUnloadWarning(dirty: boolean) {
  useEffect(() => {
    if (!dirty) return;
    function warn(event: BeforeUnloadEvent) {
      event.preventDefault();
      event.returnValue = true;
    }
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
}
