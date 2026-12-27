import { expect, test } from "@playwright/test";
import type { PlanNode, PlanResponse } from "../src/lib/plans-api";

test("estimated plans are explicit, database generated and responsive", async ({
  page,
}, testInfo) => {
  const errors: string[] = [];
  let planRequests = 0;
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("request", (request) => {
    if (request.url().includes("/api/plans/explain")) planRequests += 1;
  });
  await page.goto("/analyzer");
  await expect(
    page.getByRole("heading", { name: "SQL Analyzer" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Get estimated PostgreSQL plan" }),
  ).toBeVisible();
  expect(planRequests).toBe(0);
  await page
    .getByRole("button", { name: "Get estimated PostgreSQL plan" })
    .click();
  const examples = page.getByLabel("Synthetic plan examples");
  const requestPlan = async (label: string) => {
    await examples.selectOption({ label });
    const responsePromise = page.waitForResponse("**/api/plans/explain");
    await page.getByRole("button", { name: "Get estimated plan" }).click();
    const response = await responsePromise;
    expect(response.status()).toBe(200);
    const result = await response.json();
    await expect(
      page.getByText(/Estimated plan · .* · PostgreSQL/),
    ).toBeVisible();
    return result as PlanResponse;
  };
  const indexed = await requestPlan("Product by primary key · index lookup");
  expect(indexed.plan_type).toBe("estimated");
  const nodeTypes = (node: PlanNode): string[] => [
    node.node_type,
    ...node.children.flatMap(nodeTypes),
  ];
  expect(nodeTypes(indexed.root).join(" ")).toMatch(/Index/);
  expect(indexed.warnings.join(" ").toLowerCase()).toContain("actual loops");
  await page.screenshot({
    path: `../evidence/screenshots/day-06-${testInfo.project.name}-estimated-index-plan.png`,
    fullPage: true,
  });
  const editor = page.getByRole("textbox", { name: "SQL query" });
  await editor.fill("SELECT id FROM orders");
  await expect(
    page.getByLabel("SQL input · read-only estimated plan"),
  ).toHaveValue("SELECT id FROM orders");
  await expect(page.getByText(/Estimated plan · .* · PostgreSQL/)).toHaveCount(
    0,
  );
  const joined = await requestPlan("Order/customer join");
  expect(nodeTypes(joined.root).join(" ")).toMatch(/Join/);
  const aggregated = await requestPlan("Category count and sort");
  expect(nodeTypes(aggregated.root).join(" ")).toMatch(/Aggregate/);
  const failedResponse = page.waitForResponse("**/api/plans/explain");
  await page
    .getByLabel("SQL input · read-only estimated plan")
    .fill("SELECT pg_sleep(1) FROM orders");
  await expect(page.getByText(/Estimated plan · .* · PostgreSQL/)).toHaveCount(
    0,
  );
  await page.getByRole("button", { name: "Get estimated plan" }).click();
  expect((await failedResponse).status()).toBe(422);
  await expect(page.getByRole("alert")).toContainText("managed-table SELECTs");
  expect(planRequests).toBe(4);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  expect(errors).toEqual([]);
});

test("changing context releases pending schema work and a stale plan clears old results", async ({
  page,
}) => {
  await page.route("**/api/database/status", (route) =>
    route.fulfill({
      json: {
        configured: true,
        connected: true,
        profile: "Local fixture",
        generation: 1,
        plan_available: true,
        database: "fixture_db",
        postgres_version: "17",
      },
    }),
  );
  await page.goto("/analyzer");
  const context = page.getByLabel("Database context");
  await context.selectOption("external");
  await page
    .getByRole("textbox", { name: "SQL query" })
    .fill("SELECT id FROM orders");
  const analyze = page.getByRole("button", { name: "Analyze with schema" });
  let release!: () => void;
  const delay = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/api/database/analyze", async (route) => {
    await delay;
    await route.fulfill({
      json: {
        observations: [],
        limitations: [],
        profile: "Local fixture",
        database: "fixture_db",
      },
    });
  });
  const started = page.waitForRequest("**/api/database/analyze");
  await analyze.click();
  await started;
  await context.selectOption("managed_demo");
  await context.selectOption("external");
  release();
  await expect(analyze).toBeEnabled();
  await analyze.click();
  const observations = page.getByRole("heading", {
    name: /Schema-aware observations/,
  });
  await expect(observations).toBeVisible();
  await page.route("**/api/plans/explain", (route) =>
    route.fulfill({ status: 409, json: { code: "stale_profile" } }),
  );
  await page
    .getByRole("button", { name: "Get estimated PostgreSQL plan" })
    .click();
  await page.getByRole("button", { name: "Get estimated plan" }).click();
  await expect(page.getByRole("alert")).toContainText("Reload to select");
  await expect(observations).toHaveCount(0);
  await expect(analyze).toBeDisabled();
});
