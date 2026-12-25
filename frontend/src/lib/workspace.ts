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
    const value =
      localStorage.getItem("qf." + key) ?? sessionStorage.getItem("qf." + key);
    if (value !== null && pattern.test(value)) {
      if (localStorage.getItem("qf." + key) === null) saveSetting(key, value);
      return value;
    }
  } catch {
    /* Storage can be unavailable in private windows. */
  }
  return fallback;
}

export function saveSetting(key: string, value: string) {
  try {
    if (value) localStorage.setItem("qf." + key, value);
    else localStorage.removeItem("qf." + key);
    sessionStorage.removeItem("qf." + key);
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
