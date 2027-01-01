import { expect, test } from "@playwright/test";

test("demo dataset shows every seeded table and follows the summary API", async ({
  page,
}) => {
  const summary = await (await page.request.get("/api/demo/summary")).json();
  expect(summary).toMatchObject({
    products: 12,
    customers: 8,
    orders: 16,
    order_items: 32,
  });
  await page.goto("/");
  const card = page.getByRole("region", { name: "The demo dataset" });
  await expect(card.locator("dt")).toHaveText([
    "Products",
    "Customers",
    "Orders",
    "Order items",
  ]);
  await expect(card.locator("dd")).toHaveText(["12", "8", "16", "32"]);
  await page.route("**/api/demo/summary", (route) =>
    route.fulfill({ json: { ...summary, order_items: 0 } }),
  );
  await page.reload();
  await expect(card.locator("dd").last()).toHaveText("0");
  expect(await card.evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(
    true,
  );
});

test("real demo request, keyboard navigation and responsive shell", async ({
  page,
}, testInfo) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Overview", exact: true }),
  ).toBeVisible();
  await expect(page.getByText("PostgreSQL · Ready")).toBeVisible();
  await expect(page.getByText("SQLite · Ready")).toBeVisible();
  await expect(page.getByText("shop-v1", { exact: true })).toBeVisible();
  await page.keyboard.press("Tab");
  await expect(
    page.getByRole("link", { name: "Skip to content" }),
  ).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("main")).toBeFocused();
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({
    path: `../evidence/screenshots/day-01-${testInfo.project.name}-overview.png`,
    fullPage: true,
  });
  const [response] = await Promise.all([
    page.waitForResponse((response) =>
      response.url().includes("/api/demo/orders?limit=5"),
    ),
    page.getByRole("button", { name: "Run demo request" }).click(),
  ]);
  expect(response.status()).toBe(200);
  expect((await response.json()).length).toBe(5);
  await expect(page.getByText("200 OK · 5 orders returned")).toBeVisible();
  await expect(page.getByRole("row")).toHaveCount(6);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({
    path: `../evidence/screenshots/day-01-${testInfo.project.name}-response.png`,
    fullPage: true,
  });
  await page.getByRole("link", { name: "Traces", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Request Explorer", exact: true }),
  ).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole("heading", { name: "Request Explorer", exact: true }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Back to overview" }).click();
  await page.getByRole("link", { name: "Baselines", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Baselines", exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Evaluate budget" })).toBeDisabled();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  expect(errors).toEqual([]);
});

test("loading, failure, retry and empty response states", async ({
  page,
}, testInfo) => {
  let releaseHealth!: () => void;
  const gate = new Promise<void>((resolve) => {
    releaseHealth = resolve;
  });
  await page.route("**/api/health/ready", async (route) => {
    await gate;
    await route.continue();
  });
  await page.goto("/");
  await expect(page.getByText("Checking services…")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Run demo request" }),
  ).toBeDisabled();
  await page.screenshot({
    path: `../evidence/screenshots/day-01-${testInfo.project.name}-loading.png`,
    fullPage: true,
  });
  releaseHealth();
  await expect(
    page.getByRole("button", { name: "Run demo request" }),
  ).toBeEnabled();
  await page.route("**/api/demo/orders?limit=5", (route) =>
    route.fulfill({
      status: 503,
      contentType: "application/json",
      body: '{"detail":"Database temporarily unavailable"}',
    }),
  );
  await page.getByRole("button", { name: "Run demo request" }).click();
  await expect(page.getByRole("alert")).toContainText("HTTP 503");
  await page.screenshot({
    path: `../evidence/screenshots/day-01-${testInfo.project.name}-error.png`,
    fullPage: true,
  });
  await page.unroute("**/api/demo/orders?limit=5");
  await page.getByRole("button", { name: "Retry request" }).click();
  await expect(page.getByText("200 OK · 5 orders returned")).toBeVisible();
  await page.route("**/api/demo/orders?limit=5", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: "[]",
    }),
  );
  await page.getByRole("button", { name: "Run demo request" }).click();
  await expect(
    page.getByRole("heading", { name: "No orders found" }),
  ).toBeVisible();
  await page.screenshot({
    path: `../evidence/screenshots/day-01-${testInfo.project.name}-empty.png`,
    fullPage: true,
  });
});

test("API documentation loads without external requests", async ({
  page,
  baseURL,
}) => {
  const externalRequests: string[] = [];
  page.on("request", (request) => {
    if (new URL(request.url()).origin !== new URL(baseURL!).origin) {
      externalRequests.push(request.url());
    }
  });
  await page.goto("/docs");
  await expect(page.locator(".swagger-ui .info .title")).toContainText(
    "QueryFlight",
  );
  const operation = page.locator(".opblock-post").filter({ hasText: "/api/analysis/sql" }).first();
  await operation.locator(".opblock-summary").click();
  await operation.getByRole("button", { name: "Try it out" }).click();
  await operation.locator("textarea").first().fill(JSON.stringify({ sql: "SELECT 1" }));
  const result = page.waitForResponse("**/api/analysis/sql");
  await operation.getByRole("button", { name: "Execute", exact: true }).click();
  expect((await result).status()).toBe(200);
  expect(externalRequests).toEqual([]);
});

test("unavailable service and dataset errors recover", async ({ page }) => {
  await page.route("**/api/health/ready", (route) =>
    route.fulfill({
      status: 503,
      contentType: "application/json",
      body: JSON.stringify({
        status: "degraded",
        postgres: "unavailable",
        sqlite: "ok",
      }),
    }),
  );
  await page.route("**/api/demo/summary", (route) =>
    route.fulfill({
      status: 503,
      contentType: "application/json",
      body: "{}",
    }),
  );
  await page.goto("/");
  await expect(page.getByText("PostgreSQL · Unavailable")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Run demo request" }),
  ).toBeDisabled();
  await expect(
    page.getByRole("button", { name: "Retry dataset" }),
  ).toBeVisible();
  await page.unroute("**/api/health/ready");
  await page.unroute("**/api/demo/summary");
  await page.getByRole("button", { name: "Refresh status" }).click();
  await expect(page.getByText("PostgreSQL · Ready")).toBeVisible();
  await expect(page.getByText("shop-v1", { exact: true })).toBeVisible();
});
