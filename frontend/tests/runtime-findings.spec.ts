import { expect, test } from "@playwright/test";

const id = "00000000-0000-0000-0000-000000000005";
const summary = {
  trace_id: id,
  method: "GET",
  route: "/synthetic-state",
  started_at: "2026-01-01T00:00:00Z",
  status_code: 200,
  duration_ms: 10,
  outcome: "completed",
  query_count: 1,
  sql_duration_ms: 5,
  dropped_queries: 0,
};
const analysis = {
  engine_version: "test-fixture",
  trace_id: id,
  status: "complete",
  thresholds: {
    repeat_min: 3,
    nplus_min: 3,
    slow_ms: 100,
    cumulative_ms: 50,
    max_findings: 20,
  },
  groups: [],
  findings: [],
  finding_count: 0,
  omitted_findings: 0,
  analyzed_events: 1,
  ungrouped_events: 0,
  incomplete_reasons: [],
};
const detail = {
  ...summary,
  queries: [
    {
      trace_id: id,
      order: 1,
      duration_ms: 5,
      success: true,
      statement: "SELECT :parameter",
      fingerprint: "synthetic",
      fingerprint_version: "test-fixture",
      source: null,
    },
  ],
  analysis,
};

test("real lazy/eager comparison, findings, groups and event navigation", async ({
  page,
}, testInfo) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await page.goto("/traces");
  await page
    .getByRole("button", { name: "Compare lazy and eager loading" })
    .click();
  await expect(
    page.getByText("Equivalent results verified: 5 orders and their items."),
  ).toBeVisible();
  for (const count of [6, 2, 1])
    await expect(
      page.getByText(`${count} recorded SQL queries`, { exact: true }),
    ).toBeVisible();
  await expect(page.getByText(/4 fewer SQL executions observed/)).toBeVisible();
  const finding = page
    .locator("details[data-finding]")
    .filter({ hasText: "Potential N+1" });
  await finding.locator("summary").first().focus();
  await page.keyboard.press("Enter");
  await expect(
    finding.getByText(/Severity: (low|medium|high) · Confidence: medium/),
  ).toBeVisible();
  await expect(finding.getByText(/not a proven defect/)).toBeVisible();
  await expect(
    finding.getByRole("heading", { name: "Supporting evidence" }),
  ).toBeVisible();
  await expect(finding.getByText(/selectinload/)).toBeVisible();
  await finding
    .getByText("Thresholds, missing evidence and rule details", { exact: true })
    .click();
  await expect(
    finding.getByText(/Parameter values and equality/),
  ).toBeVisible();
  await page.locator("details[data-groups] > summary").click();
  const group = page.locator("details[data-group]").nth(1);
  await group.locator("summary").click();
  await expect(group.getByText(/5 succeeded · 0 failed/)).toBeVisible();
  await expect(group.locator("pre")).toContainText("order_items.order_id");
  await expect(group.getByText(/Source: Not captured/)).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({
    path: `../evidence/screenshots/day-05-${testInfo.project.name}-findings.png`,
    fullPage: true,
  });
  await finding
    .getByRole("button", { name: "Inspect query 2", exact: true })
    .focus();
  await page.keyboard.press("Enter");
  const query = page.locator("#sql-event-2");
  await expect(query).toHaveAttribute("open", "");
  await expect(query.locator("summary")).toBeFocused();
  await expect(query.getByLabel("Sanitized SQL for query 2")).toBeVisible();
  await query.getByRole("button", { name: "Open in SQL Analyzer" }).click();
  await expect(page.getByRole("note")).toContainText("Captured sanitized SQL");
  await expect(page.locator(".cm-content")).toContainText(
    "order_items.order_id",
  );
  await page.goBack();
  await expect(
    page.getByRole("heading", { name: "Runtime Findings" }),
  ).toBeVisible();
  // Compare again after navigation; component state is intentionally not persisted.
  await page
    .getByRole("button", { name: "Compare lazy and eager loading" })
    .click();
  await expect(
    page.getByText("Equivalent results verified: 5 orders and their items."),
  ).toBeVisible();
  await page.getByRole("button", { name: "Inspect eager trace" }).click();
  await expect(
    page.getByText("Potential N+1 relationship-loading pattern", {
      exact: true,
    }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "Inspect healthy trace" }).click();
  await expect(page.getByText("1 queries", { exact: true })).toBeVisible();
  await expect(
    page.getByText("Potential N+1 relationship-loading pattern", {
      exact: true,
    }),
  ).toHaveCount(0);
  await page.screenshot({
    path: `../evidence/screenshots/day-05-${testInfo.project.name}-healthy.png`,
    fullPage: true,
  });
  expect(errors).toEqual([]);
});

test("analysis loading, partial, unavailable and detail error preserve captured events", async ({
  page,
}, testInfo) => {
  await page.route("**/api/traces?*", (route) =>
    route.fulfill({
      json: {
        items: [summary],
        total: 1,
        retained_count: 1,
        successful_count: 1,
        failed_count: 0,
        capacity: 100,
        max_page_size: 25,
        limit: 25,
        offset: 0,
      },
    }),
  );
  let release: (() => void) | undefined;
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  let state = "partial";
  await page.route(`**/api/traces/${id}`, async (route) => {
    await gate;
    if (state === "error")
      return route.fulfill({
        status: 503,
        json: { detail: "Synthetic fixture" },
      });
    return route.fulfill({
      json: {
        ...detail,
        dropped_queries: state === "partial" ? 8 : 0,
        analysis: {
          ...analysis,
          status: state,
          incomplete_reasons: [
            state === "partial"
              ? "Trace is truncated; only retained evidence is analyzed."
              : "Runtime analysis could not be completed safely.",
          ],
        },
      },
    });
  });
  await page.goto(`/traces?trace=${id}`);
  await expect(page.getByText("Loading request details…")).toBeVisible();
  release!();
  await expect(
    page.getByText("Incomplete analysis", { exact: true }),
  ).toBeVisible();
  await expect(page.getByText(/Truncated capture: 8/)).toBeVisible();
  await expect(
    page.getByText(/only retained evidence is analyzed/),
  ).toBeVisible();
  await page.screenshot({
    path: `../evidence/screenshots/day-05-${testInfo.project.name}-partial-fixture.png`,
    fullPage: true,
  });
  await expect(
    page.getByText(/No runtime findings detected using the current thresholds/),
  ).toBeVisible();
  state = "unavailable";
  await page.getByRole("button", { name: "Refresh traces" }).click();
  await expect(page.getByText(/Analysis unavailable/)).toBeVisible();
  await expect(page.getByText(/No runtime findings detected/)).toHaveCount(0);
  await page.locator("#sql-event-1 > summary").click();
  await expect(page.getByLabel("Sanitized SQL for query 1")).toBeVisible();
  state = "error";
  await page.getByRole("button", { name: "Refresh traces" }).click();
  await expect(
    page.getByRole("button", { name: "Retry details" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Runtime Findings" }),
  ).toHaveCount(0);
});

test("comparison prevents overlap and rejects incomplete capture", async ({
  page,
}) => {
  await page.route("**/api/runtime-demo/orders-lazy", (route) =>
    route.fulfill({ json: { trace_id: id, orders: [{ id: 1, items: [] }] } }),
  );
  let release: (() => void) | undefined;
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(`**/api/traces/${id}`, async (route) => {
    await gate;
    return route.fulfill({ json: { ...detail, dropped_queries: 2 } });
  });
  await page.goto("/traces");
  const button = page.getByRole("button", {
    name: "Compare lazy and eager loading",
  });
  await button.click();
  await expect(button).toBeDisabled();
  await expect(
    page.getByRole("button", { name: "Generate demo traffic" }),
  ).toBeDisabled();
  release!();
  await expect(page.getByRole("alert")).toContainText(
    "Comparison capture is incomplete",
  );
  await expect(button).toBeEnabled();
  await expect(page.getByLabel("Captured comparison results")).toHaveCount(0);
});
