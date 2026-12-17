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
    await expect(page.getByText(/Estimated plan · .* · PostgreSQL/)).toBeVisible();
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
  const joined = await requestPlan("Order/customer join");
  expect(nodeTypes(joined.root).join(" ")).toMatch(/Join/);
  const aggregated = await requestPlan("Category count and sort");
  expect(nodeTypes(aggregated.root).join(" ")).toMatch(/Aggregate/);
  const failedResponse = page.waitForResponse("**/api/plans/explain");
  await page
    .getByLabel("SQL input · read-only estimated plan")
    .fill("SELECT pg_sleep(1) FROM orders");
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
