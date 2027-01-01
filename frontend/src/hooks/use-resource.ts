import { useCallback, useEffect, useState } from "react";
import { errorMessage } from "@/lib/api";

export type Resource<T> =
  | { status: "loading" }
  | { status: "success"; data: T }
  | { status: "error"; message: string };

export function useResource<T>(loader: (signal: AbortSignal) => Promise<T>) {
  const [resource, setResource] = useState<Resource<T>>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);
  const reload = useCallback(() => {
    setResource({ status: "loading" });
    setAttempt((value) => value + 1);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    loader(controller.signal).then(
      (data) => {
        if (!controller.signal.aborted)
          setResource({ status: "success", data });
      },
      (error: unknown) => {
        if (!controller.signal.aborted)
          setResource({ status: "error", message: errorMessage(error) });
      },
    );
    return () => controller.abort();
  }, [loader, attempt]);

  return { resource, reload };
}
