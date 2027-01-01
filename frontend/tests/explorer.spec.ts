import { expect, test } from "@playwright/test";

const id = "00000000-0000-0000-0000-000000000001";
const otherId = "00000000-0000-0000-0000-000000000002";
const item = {
  trace_id: id,
  method: "GET",
  route: "/fixture/{id}",
  started_at: "2026-01-01T00:00:00Z",
  status_code: 200,
  duration_ms: 12,
  outcome: "completed",
  query_count: 1,
  sql_duration_ms: 4,
  dropped_queries: 0,
};
const pageData = {
  items: [item],
  total: 1,
  retained_count: 1,
  successful_count: 1,
  failed_count: 0,
  capacity: 100,
  max_page_size: 25,
  limit: 25,
  offset: 0,
};
const detail = {
  ...item,
  queries: [
    {
      trace_id: id,
      order: 1,
      duration_ms: 4,
      success: true,
      statement: "SELECT :parameter",
      fingerprint: "a".repeat(64),
      fingerprint_version: "qf-runtime-v2/test-fixture",
      source: null,
    },
  ],
};

async function noOverflow(page: import("@playwright/test").Page) {
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
}

test("real captured demo, selection, copy and static analyzer handoff", async ({
  page,
  context,
}, testInfo) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (message) => {
    if (message.type() === "error" && !message.text().includes("503"))
      errors.push(message.text());
  });
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.goto("/");
  await page.getByRole("link", { name: "Explore runtime demo" }).click();
  await expect(
    page.getByRole("heading", { name: "Request Explorer", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Generate demo traffic" }).click();
  await expect(
    page.getByText(
      "3 real requests captured, including one intentional HTTP 503 / SQL failure.",
    ),
  ).toBeVisible();
  await page.getByLabel("Endpoint search").fill("/multiple");
  await page.getByLabel("HTTP method").selectOption("GET");
  await page.getByLabel("Response status").fill("200");
  await page.getByRole("button", { name: "Apply filters" }).click();
  await page
    .getByRole("button", { name: "GET /multiple", exact: true })
    .first()
    .click();
  await expect(
    page.getByRole("heading", { name: "Request details" }),
  ).toBeVisible();
  await expect(page.getByText("3 queries", { exact: true })).toBeVisible();
  const query = page.locator("details[data-query]").first();
  await query.locator("summary").focus();
  await page.keyboard.press("Enter");
  await expect(query.getByLabel("Sanitized SQL for query 1")).toBeVisible();
  await query.getByRole("button", { name: "Copy sanitized SQL" }).click();
  await expect(query.getByRole("status")).toHaveText("Sanitized SQL copied.");
  const copied = await page.evaluate(() => navigator.clipboard.readText());
  expect(copied).toContain("SELECT");
  expect(copied).not.toContain("%(value)");
  await noOverflow(page);
  await page.screenshot({
    path: `../evidence/screenshots/day-04-${testInfo.project.name}-request.png`,
    fullPage: true,
  });
  await query.getByRole("button", { name: "Open in SQL Analyzer" }).click();
  await expect(
    page.getByRole("heading", { name: "SQL Analyzer", exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("note")).toContainText("Captured sanitized SQL");
  await expect(page.locator(".cm-content")).toContainText(copied);
  await page.getByRole("button", { name: "Analyze SQL", exact: true }).click();
  await expect(
    page.getByText("Query fingerprint", { exact: true }),
  ).toBeVisible();
  expect(errors).toEqual([]);
});

test("filters, bounded pagination and selected-request reload", async ({
  page,
}) => {
  const requests: URL[] = [];
  await page.route("**/api/traces?*", (route) => {
    const url = new URL(route.request().url());
    requests.push(url);
    const offset = Number(url.searchParams.get("offset"));
    return route.fulfill({
      json: {
        ...pageData,
        limit: 1,
        total: 2,
        retained_count: 2,
        offset,
        items: [
          {
            ...item,
            trace_id: offset ? otherId : id,
            route: offset ? "/second" : "/first",
          },
        ],
      },
    });
  });
  await page.route(`**/api/traces/${otherId}`, (route) =>
    route.fulfill({ json: { ...detail, trace_id: otherId, route: "/second" } }),
  );
  await page.goto("/traces");
  await page.getByLabel("Endpoint search").fill("/fixture");
  await page.getByLabel("HTTP method").selectOption("POST");
  await page.getByLabel("Response status").fill("503");
  await page.getByRole("button", { name: "Apply filters" }).click();
  await expect
    .poll(() => requests.at(-1)?.searchParams.get("status"))
    .toBe("503");
  expect(requests.at(-1)?.searchParams.get("method")).toBe("POST");
  expect(requests.at(-1)?.searchParams.get("endpoint")).toBe("/fixture");
  await page.getByRole("button", { name: "Next page" }).click();
  await expect(page.getByRole("button", { name: "GET /second" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Next page" })).toBeDisabled();
  await page.getByRole("button", { name: "GET /second" }).click();
  await expect(
    page.getByRole("button", { name: "GET /second" }),
  ).toHaveAttribute("aria-pressed", "true");
  await page.reload();
  await expect(
    page.getByRole("heading", { name: "Request details" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Refresh traces" }).click();
  await expect(page.getByRole("button", { name: "GET /first" })).toBeVisible();
});

test("loading, empty, error and retry states", async ({ page }, testInfo) => {
  let release!: () => void;
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  let fail = false;
  await page.route("**/api/traces?*", async (route) => {
    await gate;
    return fail
      ? route.fulfill({ status: 503, json: {} })
      : route.fulfill({
          json: {
            ...pageData,
            items: [],
            total: 0,
            retained_count: 0,
            successful_count: 0,
          },
        });
  });
  await page.goto("/traces");
  await expect(page.getByText("Loading captured traces…")).toBeVisible();
  release();
  await expect(
    page.getByRole("heading", { name: "No captured requests yet" }),
  ).toBeVisible();
  await noOverflow(page);
  await page.screenshot({
    path: `../evidence/screenshots/day-04-${testInfo.project.name}-empty.png`,
    fullPage: true,
  });
  fail = true;
  await page.getByRole("button", { name: "Refresh traces" }).click();
  await expect(page.getByRole("alert")).toContainText("HTTP 503");
  fail = false;
  await page.getByRole("button", { name: "Retry traces" }).click();
  await expect(
    page.getByRole("heading", { name: "No captured requests yet" }),
  ).toBeVisible();
});

test("missing trace and no matching requests", async ({ page }) => {
  await page.route("**/api/traces?*", (route) =>
    route.fulfill({ json: { ...pageData, items: [], total: 0 } }),
  );
  await page.route(`**/api/traces/${id}`, (route) =>
    route.fulfill({ status: 404, json: { detail: "Trace not retained" } }),
  );
  await page.goto(`/traces?trace=${id}`);
  await expect(page.getByRole("alert")).toContainText("may have been evicted");
  await expect(
    page.getByRole("heading", { name: "No matching requests" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Retry details" }).click();
  await expect(page.getByRole("alert")).toContainText("no longer retained");
});

test("long untrusted SQL, source metadata, missing SQL and dropped events", async ({
  page,
}, testInfo) => {
  const statement =
    "SELECT '<img src=x onerror=window.injected=true>', " +
    "identifier_".repeat(350);
  await page.route("**/api/traces?*", (route) =>
    route.fulfill({ json: pageData }),
  );
  await page.route(`**/api/traces/${id}`, (route) =>
    route.fulfill({
      json: {
        ...detail,
        dropped_queries: 7,
        queries: [
          {
            ...detail.queries[0],
            statement,
            success: false,
            source: { file: "app/service.py", line: 42, function: "load" },
          },
          {
            ...detail.queries[0],
            order: 2,
            statement: null,
            fingerprint: null,
          },
        ],
      },
    }),
  );
  await page.goto(`/traces?trace=${id}`);
  await expect(
    page.getByText("Truncated capture:", { exact: false }),
  ).toBeVisible();
  await page.locator("details[data-query]").first().locator("summary").click();
  await expect(page.getByText("app/service.py:42 · load")).toBeVisible();
  await expect(
    page
      .locator("details[data-query]")
      .first()
      .getByText("Failed", { exact: true }),
  ).toBeVisible();
  expect(
    await page.evaluate(() => Reflect.get(window, "injected")),
  ).toBeUndefined();
  await noOverflow(page);
  await page.screenshot({
    path: `../evidence/screenshots/day-04-${testInfo.project.name}-sql.png`,
    fullPage: true,
  });
  await page.locator("details[data-query]").nth(1).locator("summary").click();
  await expect(
    page.getByText("No safe statement was captured.", { exact: false }),
  ).toBeVisible();
});

test("demo action prevents overlap and reports failures", async ({ page }) => {
  await page.route("**/api/traces?*", (route) =>
    route.fulfill({ json: pageData }),
  );
  let release!: () => void;
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  let calls = 0;
  await page.route("**/api/runtime-demo/healthy", async (route) => {
    calls++;
    await gate;
    await route.fulfill({ status: 503, json: {} });
  });
  await page.goto("/traces");
  await page.getByRole("button", { name: "Generate demo traffic" }).click();
  await expect(
    page.getByRole("button", { name: "Generating demo requests…" }),
  ).toBeDisabled();
  await expect(page.getByText("Generating request 1 of 3…")).toBeVisible();
  release();
  await expect(page.getByRole("alert")).toContainText("expected 200");
  expect(calls).toBe(1);
  await expect(
    page.getByRole("button", { name: "Generate demo traffic" }),
  ).toBeEnabled();
});

test("late detail response cannot replace the selected request", async ({
  page,
}) => {
  await page.route("**/api/traces?*", (route) =>
    route.fulfill({
      json: {
        ...pageData,
        items: [item, { ...item, trace_id: otherId, route: "/other" }],
        total: 2,
      },
    }),
  );
  let release!: () => void;
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(`**/api/traces/${id}`, async (route) => {
    await gate;
    await route.fulfill({ json: detail });
  });
  await page.route(`**/api/traces/${otherId}`, (route) =>
    route.fulfill({ json: { ...detail, trace_id: otherId, route: "/other" } }),
  );
  await page.goto("/traces");
  await page.getByRole("button", { name: "GET /fixture/{id}" }).click();
  await expect(page.getByText("Loading request details…")).toBeVisible();
  await page.getByRole("button", { name: "GET /other" }).click();
  await expect(
    page.locator('section[aria-labelledby="request-detail"]'),
  ).toContainText(otherId);
  release();
  await expect(
    page.locator('section[aria-labelledby="request-detail"]'),
  ).not.toContainText(id);
});

test("unsupported sanitized analysis reports an explanation without executing SQL", async ({
  page,
}) => {
  await page.route("**/api/traces?*", (route) =>
    route.fulfill({ json: pageData }),
  );
  await page.route(`**/api/traces/${id}`, (route) =>
    route.fulfill({ json: detail }),
  );
  await page.route("**/api/analysis/sql", (route) =>
    route.fulfill({
      status: 400,
      json: { message: "This sanitized representation could not be parsed." },
    }),
  );
  await page.goto(`/traces?trace=${id}`);
  await page.locator("details[data-query]").first().locator("summary").click();
  await page.getByRole("button", { name: "Open in SQL Analyzer" }).click();
  await page.getByRole("button", { name: "Analyze SQL", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText("could not be parsed");
  await expect(page.getByRole("note")).toContainText(
    "do not substitute sensitive values",
  );
});
