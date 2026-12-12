import { expect, test } from "@playwright/test";

test("real analysis, evidence, structure and responsive editor", async ({
  page,
  baseURL,
}, info) => {
  const errors: string[] = [];
  const external: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("request", (r) => {
    if (new URL(r.url()).origin !== new URL(baseURL!).origin)
      external.push(r.url());
  });
  await page.goto("/analyzer");
  await expect(
    page.getByRole("heading", { name: "Start with a query" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Analyze SQL" }),
  ).toBeDisabled();
  await page.keyboard.press("Tab");
  await expect(
    page.getByRole("link", { name: "Skip to content" }),
  ).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("main")).toBeFocused();
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({
    path: `../evidence/screenshots/day-02-${info.project.name}-empty.png`,
    fullPage: true,
  });
  await page
    .getByLabel("Synthetic examples")
    .selectOption({ label: "Patterns to inspect" });
  const responsePromise = page.waitForResponse("**/api/analysis/sql");
  await page.getByRole("button", { name: "Analyze SQL" }).click();
  const response = await responsePromise;
  expect(response.status()).toBe(200);
  const result = await response.json();
  expect(result.findings.map((f: { rule_id: string }) => f.rule_id)).toEqual([
    "QF001",
    "QF004",
    "QF006",
    "QF007",
  ]);
  await expect(
    page.getByRole("heading", { name: "Analysis complete" }),
  ).toBeVisible();
  await expect(
    page.getByText(result.fingerprint, { exact: true }),
  ).toBeVisible();
  const evidence = page
    .locator("summary")
    .filter({ hasText: "Leading wildcard pattern" });
  await evidence.focus();
  await page.keyboard.press("Enter");
  await expect(
    evidence
      .locator("..")
      .getByText("Not runtime verified · No SQL was executed", {
        exact: true,
      }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({
    path: `../evidence/screenshots/day-02-${info.project.name}-findings.png`,
    fullPage: true,
  });
  await page
    .getByLabel("Synthetic examples")
    .selectOption({ label: "CTE and window function" });
  await expect(
    page.getByRole("heading", { name: "Analysis complete" }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "Analyze SQL" }).click();
  await expect(
    page.getByText("No findings from the supported static rules.", {
      exact: false,
    }),
  ).toBeVisible();
  await page.locator("summary").filter({ hasText: "Query block 1" }).click();
  await expect(
    page.getByRole("heading", { name: "Windows", exact: true }),
  ).toBeVisible();
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({
    path: `../evidence/screenshots/day-02-${info.project.name}-structure.png`,
    fullPage: true,
  });
  await page.reload();
  await expect(
    page.getByRole("heading", { name: "Start with a query" }),
  ).toBeVisible();
  expect(errors).toEqual([]);
  expect(external).toEqual([]);
});

test("editor validation, real parse errors and recovery", async ({
  page,
}, info) => {
  await page.goto("/analyzer");
  const editor = page.getByRole("textbox", { name: "SQL query" });
  await editor.fill("SELECT (");
  await page.getByRole("button", { name: "Analyze SQL" }).click();
  await expect(page.getByRole("alert")).toContainText(
    "SQL could not be parsed",
  );
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({
    path: `../evidence/screenshots/day-02-${info.project.name}-error.png`,
    fullPage: true,
  });
  await editor.fill("SELECT 1; SELECT 2");
  await page.getByRole("button", { name: "Analyze SQL" }).click();
  await expect(page.getByRole("alert")).toContainText(
    "exactly one SQL statement",
  );
  await editor.fill("SELECT " + "x".repeat(32000));
  await expect(
    page.getByRole("button", { name: "Analyze SQL" }),
  ).toBeDisabled();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await editor.fill("SELECT 1");
  await page.getByRole("button", { name: "Analyze SQL" }).click();
  await expect(
    page.getByRole("heading", { name: "Analysis complete" }),
  ).toBeVisible();
});

test("controlled loading, busy error and stale response cancellation", async ({
  page,
}, info) => {
  let release!: () => void;
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/api/analysis/sql", async (route) => {
    await gate;
    await route.fulfill({
      status: 503,
      contentType: "application/json",
      body: JSON.stringify({
        code: "busy",
        message: "Two analyses are already running. Please retry shortly.",
      }),
    });
  });
  await page.goto("/analyzer");
  await page
    .getByLabel("Synthetic examples")
    .selectOption({ label: "Filtered orders" });
  await page.getByRole("button", { name: "Analyze SQL" }).click();
  await expect(page.getByRole("status")).toContainText(
    "Parsing and applying static rules",
  );
  await expect(page.getByRole("button", { name: "Analyzing…" })).toBeDisabled();
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({
    path: `../evidence/screenshots/day-02-${info.project.name}-loading.png`,
    fullPage: true,
  });
  release();
  await expect(page.getByRole("alert")).toContainText(
    "Two analyses are already running",
  );
  let releaseStale!: () => void;
  const staleGate = new Promise<void>((resolve) => {
    releaseStale = resolve;
  });
  await page.unroute("**/api/analysis/sql");
  await page.route("**/api/analysis/sql", async (route) => {
    await staleGate;
    await route.fulfill({
      status: 503,
      contentType: "application/json",
      body: JSON.stringify({ message: "Stale failure" }),
    });
  });
  await page.getByRole("button", { name: "Analyze SQL" }).click();
  await expect(page.getByRole("status")).toBeVisible();
  await page.getByRole("textbox", { name: "SQL query" }).fill("SELECT 2");
  releaseStale();
  await expect(
    page.getByRole("heading", { name: "Start with a query" }),
  ).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);
  await page.unroute("**/api/analysis/sql");
  await page.getByRole("button", { name: "Analyze SQL" }).click();
  await expect(
    page.getByRole("heading", { name: "Analysis complete" }),
  ).toBeVisible();
});
