import { expect, test } from "@playwright/test";

test("database-only mode explores and analyzes a real read-only PostgreSQL profile", async ({ page }, testInfo) => {
  test.skip(
    testInfo.project.name === "mobile",
    "Run the shared database lifecycle once, then verify mobile viewport in the same workflow.",
  );
  const pageErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));

  await page.request.delete("/api/database/connection");
  await page.goto("/database");
  await expect(page.getByRole("heading", { name: "Database Explorer" })).toBeVisible();
  await expect(page.getByText("Existing application dev")).toBeVisible();
  const verified = page.waitForResponse("**/api/database/connection/verify");
  await page.getByRole("button", { name: "Test connection" }).click();
  expect((await verified).status()).toBe(200);
  await expect(page.getByText(/Verified Existing application dev/)).toBeVisible();

  const connected = page.waitForResponse("**/api/database/connection");
  await page.getByRole("button", { name: "Connect", exact: true }).click();
  expect((await connected).status()).toBe(200);
  await expect(page.getByText(/Connected · read-only/)).toBeVisible();
  await expect(page.getByLabel("Schema", { exact: true })).toHaveValue("app");
  await expect(page.getByRole("button", { name: "Inspect app.orders" })).toBeVisible();
  await page.getByRole("button", { name: "Inspect app.orders" }).click();
  await expect(page.getByRole("heading", { name: "app.orders" })).toBeVisible();
  await expect(page.getByText("ix_orders_customer_status")).toBeVisible();
  await expect(page.getByText("Foreign key")).toBeVisible();
  await expect(page.getByText("Avery Sample")).toHaveCount(0);
  await page.screenshot({
    path: `../evidence/screenshots/day-07-external-database-${testInfo.project.name}.png`,
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByRole("heading", { name: "app.orders" })).toBeVisible();
  await page.screenshot({
    path: "../evidence/screenshots/day-07-external-database-mobile.png",
    fullPage: true,
  });

  await page.goto("/analyzer");
  await page.getByLabel("Database context").selectOption("external");
  const editor = page.getByRole("textbox", { name: "SQL query" });
  await editor.fill("SELECT id, customer_id FROM orders WHERE customer_id = 1");
  const analyzed = page.waitForResponse("**/api/database/analyze");
  await page.getByRole("button", { name: "Analyze with schema" }).click();
  const analysisResponse = await analyzed;
  expect(analysisResponse.status(), await analysisResponse.text()).toBe(200);
  await expect(page.getByText("Existing index starts with this column")).toBeVisible();

  await page.getByRole("button", { name: "Get estimated PostgreSQL plan" }).click();
  const plan = page.waitForResponse("**/api/plans/explain");
  await page.getByRole("button", { name: "Get estimated plan" }).click();
  expect((await plan).status()).toBe(200);
  await expect(page.getByText(/Estimated plan · Existing application dev/)).toBeVisible();
  await expect(page.getByText("Root total cost · planner units", { exact: true })).toBeVisible();

  await page.goto("/database");
  await page.getByRole("button", { name: "Disconnect" }).click();
  await expect(page.getByText("Not verified")).toBeVisible();
  await expect(page.getByRole("button", { name: "Connect", exact: true })).toBeEnabled();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  expect(pageErrors).toEqual([]);
});
