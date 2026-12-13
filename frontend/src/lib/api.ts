export interface Health {
  status: "ready" | "degraded";
  postgres: "ok" | "unavailable";
  sqlite: "ok" | "unavailable";
}

export interface Summary {
  fixture_version: string | null;
  products: number;
  customers: number;
  orders: number;
  order_items: number;
  currency: "USD";
}

export interface Order {
  id: number;
  customer: string;
  created_at: string;
  status: "pending" | "shipped" | "delivered";
  items: { product: string; quantity: number; unit_price_cents: number }[];
  total_cents: number;
}

export async function get<T>(
  path: string,
  signal?: AbortSignal,
  acceptDegraded = false,
): Promise<T> {
  const timeout = AbortSignal.timeout(15000);
  const response = await fetch(path, {
    signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
  });
  if (!response.ok && !(acceptDegraded && response.status === 503)) {
    throw new Error(
      `Request failed (HTTP ${response.status}). Check the local API and database, then retry.`,
    );
  }
  return response.json() as Promise<T>;
}

export const getHealth = (signal?: AbortSignal) =>
  get<Health>("/api/health/ready", signal, true);
export const getSummary = (signal?: AbortSignal) =>
  get<Summary>("/api/demo/summary", signal);
export const getOrders = () => get<Order[]>("/api/demo/orders?limit=5");

export function errorMessage(error: unknown) {
  if (error instanceof DOMException && error.name === "TimeoutError") {
    return "The request timed out after 15 seconds. Check the local services and retry.";
  }
  return error instanceof Error
    ? error.message
    : "Could not reach the local API. Please retry.";
}
