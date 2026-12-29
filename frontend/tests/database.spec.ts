import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { expect, test } from "@playwright/test";

// The disposable fixture credential must never enter a Playwright trace.
test.use({ trace: "off", screenshot: "off", video: "off" });
function fixture(...args: string[]) {
  return execFileSync(
    "docker",
    [
      "compose",
      "--profile",
      "database-demo",
      "exec",
      "-T",
      "external-db",
      ...args,
    ],
    { cwd: "..", encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] },
  ).trim();
}
function sourceDigest() {
  const dump = fixture(
    "pg_dump",
    "-U",
    "external_owner",
    "-d",
    "queryflight_external",
    "-n",
    "app",
    "--no-owner",
  );
  return createHash("sha256")
    .update(
      dump
        .split("\n")
        .filter((line) => !line.startsWith("\\"))
        .join("\n"),
    )
    .digest("hex");
}

test("database-only mode explores and analyzes a real read-only PostgreSQL profile", async ({
  page,
}, testInfo) => {
  test.skip(
    testInfo.project.name === "mobile",
    "Run the shared database lifecycle once, then verify mobile viewport in the same workflow.",
  );
  const pageErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));

  test.setTimeout(100000);
  const priorSandbox = await page.request.get("/api/sandbox/status");
  expect(priorSandbox.ok()).toBe(true);
  expect(["not_created", "deleted"]).toContain(
    (await priorSandbox.json()).state,
  );

  await page.request.delete("/api/database/connection", { headers: { "X-QueryFlight": "1" } });
  await page.goto("/database");
  await expect(
    page.getByRole("heading", { name: "Database Explorer" }),
  ).toBeVisible();
  await expect(page.getByText("Existing application dev")).toBeVisible();
  const verified = page.waitForResponse("**/api/database/connection/verify");
  await page.getByRole("button", { name: "Test connection" }).click();
  expect((await verified).status()).toBe(200);
  await expect(
    page.getByText(/Verified Existing application dev/),
  ).toBeVisible();

  const connected = page.waitForResponse("**/api/database/connection");
  await page.getByRole("button", { name: "Connect", exact: true }).click();
  expect((await connected).status()).toBe(200);
  await expect(page.getByText(/Connected · read-only/)).toBeVisible();
  await expect(page.getByLabel("Schema", { exact: true })).toHaveValue("app");
  await expect(
    page.getByRole("button", { name: "Inspect app.orders" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Inspect app.orders" }).click();
  await expect(page.getByRole("heading", { name: "app.orders" })).toBeVisible();
  await expect(page.getByText("ix_orders_customer_status")).toBeVisible();
  await expect(page.getByText("Foreign key")).toBeVisible();
  await expect(page.getByText("Avery Sample")).toHaveCount(0);
  await page.screenshot({
    path: `../evidence/screenshots/day-09-external-database-${testInfo.project.name}.png`,
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByRole("heading", { name: "app.orders" })).toBeVisible();
  await page.screenshot({
    path: "../evidence/screenshots/day-09-external-database-mobile.png",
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
  await expect(
    page.getByText("Existing index starts with this column"),
  ).toBeVisible();

  await page
    .getByRole("button", { name: "Get estimated PostgreSQL plan" })
    .click();
  const plan = page.waitForResponse("**/api/plans/explain");
  await page.getByRole("button", { name: "Get estimated plan" }).click();
  expect((await plan).status()).toBe(200);
  await expect(
    page.getByText(/Estimated plan · Existing application dev/),
  ).toBeVisible();
  await expect(
    page.getByText("Root total cost · planner units", { exact: true }),
  ).toBeVisible();

  // Preserve the original context while the other tab selects a different profile.
  const staleLab = await page.context().newPage();
  await staleLab.goto("/lab");
  await expect(staleLab.getByLabel("Source context")).toContainText(
    "Existing application dev",
  );
  const before = sourceDigest();
  await page.goto("/database");
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  const field = (name: string) => page.getByLabel(name, { exact: true });
  await button("Connect database").click();
  await field("Connection name").fill("Independent test");
  await field("Hostname").fill("external-db");
  await field("Port").fill("5432");
  await field("Database name").fill("queryflight_external");
  await field("Database username").fill("queryflight_reader");
  await page.getByRole("textbox", { name: "Permitted schemas" }).fill("app");
  const ca = fixture("cat", "/run/external-ca/server.crt");
  const secret = fixture("printenv", "EXTERNAL_DATABASE__PASSWORD");
  async function save(password: string, certificate: string) {
    await field("Database password").fill(password);
    await page.getByLabel(/Trusted CA certificate/).fill(certificate);
    await button("Inspect destination").click();
    await page.getByLabel(/I authorize/).check();
    const done = page.waitForResponse(
      (r) =>
        r.url().endsWith("/api/setup/connections") &&
        r.request().method() === "POST",
    );
    await button("Test and save").click();
    const response = await done;
    if ((await response.text()).includes(secret))
      throw Error("Credential leaked");
    return response.status();
  }
  expect(await save("invalid-fixture-input", ca)).toBe(409);
  expect(await save(secret, "")).toBe(409);
  await field("Hostname").fill("wrong-db-name");
  expect(await save(secret, ca)).toBe(409);
  await field("Hostname").fill("external-db");
  expect(await save(secret, ca)).toBe(200);
  await button("Edit Independent test").click();
  await expect(field("Database password")).toHaveValue("");
  await field("Connection name").fill("Verified test");
  expect(await save(secret, ca)).toBe(200);
  await button("Connect").click();
  await expect(button("Inspect app.orders")).toBeVisible();
  const staleList = staleLab.waitForResponse(
    "**/api/sandbox/tables?source=external*",
  );
  await staleLab.getByLabel("Source context").selectOption("external");
  expect((await staleList).status()).toBe(409);
  await expect(staleLab.getByText(/Active database changed/)).toBeVisible();
  await expect(
    staleLab.getByLabel("Source tables").getByRole("checkbox"),
  ).toHaveCount(0);
  await staleLab.close();
  await page.screenshot({
    path: "../evidence/screenshots/day-14-database-mobile.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 1440, height: 1100 });
  await page.screenshot({
    path: "../evidence/screenshots/day-14-database-desktop.png",
    fullPage: true,
  });
  await page.goto("/lab");
  await page.setViewportSize({ width: 1440, height: 1100 });
  await expect(
    page.getByRole("heading", { name: "Performance Lab" }),
  ).toBeVisible();
  await page.getByLabel("Source context").selectOption("external");
  const sourceTables = page.getByLabel("Source tables");
  const unsupportedTable = sourceTables.getByLabel(/orders/);
  await unsupportedTable.check();
  const unsupportedPreview = page.waitForResponse("**/api/sandbox/preview");
  await page.getByRole("button", { name: "Preview compatibility" }).click();
  const unsupportedResponse = await unsupportedPreview;
  expect(unsupportedResponse.status(), await unsupportedResponse.text()).toBe(
    200,
  );
  const unsupportedReport = await unsupportedResponse.json();
  expect(unsupportedReport.can_create).toBe(false);
  expect(unsupportedReport.unsupported.length).toBeGreaterThan(0);
  expect(unsupportedReport.missing_dependencies).toContain("app.customers");
  await expect(
    page.getByRole("button", { name: "Create isolated sandbox" }),
  ).toBeDisabled();
  await unsupportedTable.uncheck();
  const supportedTable = sourceTables.getByLabel(/sandbox_subjects/);
  await supportedTable.focus();
  await page.keyboard.press("Space");
  await expect(supportedTable).toBeChecked();
  const preview = page.waitForResponse("**/api/sandbox/preview");
  await page.getByRole("button", { name: "Preview compatibility" }).click();
  const previewResponse = await preview;
  expect(previewResponse.status(), await previewResponse.text()).toBe(200);
  expect((await previewResponse.json()).can_create).toBe(true);
  const create = page.waitForResponse("**/api/sandbox");
  await page.getByRole("button", { name: "Create isolated sandbox" }).click();
  const createResponse = await create;
  expect(createResponse.status(), await createResponse.text()).toBe(200);
  const sandbox = await createResponse.json();
  expect(sandbox.state).toBe("ready");
  await expect(
    page.getByText(
      "Catalog structure verified · every recreated application table started with zero records.",
    ),
  ).toBeVisible();
  await page.getByText(/app\.sandbox_subjects ·/).click();
  await expect(page.getByText("ix_sandbox_subjects_category")).toBeVisible();
  const rows = page.getByLabel("Rows · sandbox_subjects");
  await rows.fill("1000001");
  await page.getByRole("button", { name: "Preview generation" }).click();
  await expect(page.getByRole("alert")).toContainText("one million");
  // Control browser state transitions separately from the real PostgreSQL run below.
  const dataset = `/api/sandbox/${sandbox.sandbox_id}/dataset`;
  const id = "00000000-0000-4000-8000-000000000009";
  const pending = {
    id,
    completed: 10,
    total: 100,
    elapsed: 1,
    database_bytes: 8192,
  };
  let phase = "generating";
  await rows.fill("100");
  await page.getByRole("button", { name: "Preview generation" }).click();
  await page.route(dataset + "/start", (route) =>
    route.fulfill({ json: { ...pending, state: phase } }),
  );
  await page.route(dataset, (route) =>
    route.fulfill({ json: { ...pending, state: phase } }),
  );
  await page.route(dataset + "/" + id + "/cancel", (route) => {
    phase = "cancelled";
    return route.fulfill({ json: { ...pending, state: "cancelling" } });
  });
  await page.getByRole("button", { name: "Generate dataset" }).click();
  await expect(page.getByRole("button", { name: "Clear dataset" })).toHaveCount(
    0,
  );
  const cancellation = page.waitForRequest(
    (req) =>
      new URL(req.url()).pathname === dataset + "/" + id + "/cancel" &&
      req.method() === "POST",
  );
  await page.getByRole("button", { name: "Cancel generation" }).click();
  await cancellation;
  await expect(page.getByText("cancelled", { exact: true })).toBeVisible();
  await expect(page.getByText(/Verified dataset/)).toHaveCount(0);
  phase = "recovery_required";
  await page.reload();
  await page.getByLabel("Source context").selectOption("external");
  await supportedTable.check();
  await expect(
    page.getByText("recovery_required", { exact: true }),
  ).toBeVisible();
  await expect(page.getByText(/Interrupted work never/)).toBeVisible();
  await page.unroute(dataset);
  await page.unroute(dataset + "/start");
  await page.unroute(dataset + "/" + id + "/cancel");
  const recovery = dataset + "/" + id + "?confirm=true";
  await page.route(
    (url) => url.pathname + url.search === recovery,
    (route) => route.fulfill({ json: { state: "empty" } }),
    { times: 1 },
  );
  page.once("dialog", (dialog) => void dialog.accept());
  const cleared = page.waitForRequest(
    (req) => req.url().endsWith(recovery) && req.method() === "DELETE",
  );
  await page.getByRole("button", { name: "Clear dataset" }).click();
  await cleared;
  await expect(rows).toBeVisible();
  await page.getByText(/app\.sandbox_subjects ·/).click();
  await rows.fill("1000");
  await page.getByLabel("Seed", { exact: true }).fill("73");
  await page.getByLabel("Distribution").selectOption("skewed");
  await expect(page.getByText(/1,000 planned rows/)).toBeVisible();
  async function generate() {
    await page.getByRole("button", { name: "Preview generation" }).click();
    const start = page.getByRole("button", { name: "Generate dataset" });
    await start.focus();
    await page.keyboard.press("Enter");
    await expect(page.getByRole("progressbar")).toBeVisible();
    await expect(page.getByText(/Verified dataset · 1000 rows/)).toBeVisible();
  }
  await generate();
  await page.screenshot({
    path: "../evidence/screenshots/day-09-performance-lab-desktop.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({
    path: "../evidence/screenshots/day-09-performance-lab-mobile.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 1440, height: 1100 });
  page.once("dialog", (dialog) => void dialog.accept());
  await page.getByRole("button", { name: "Clear dataset" }).click();
  await generate();
  const lab = await page.context().newPage();
  await lab.goto("/experiments");
  await expect(lab.getByLabel(/Sandbox SELECT/)).toHaveValue(/region_id/);
  const review = lab.getByRole("button", { name: "Review candidates" });
  const run = lab.getByRole("button", { name: "Run experiment" });
  await review.click();
  await expect(lab.getByText(/CREATE INDEX/)).toBeVisible();
  const keys = lab.getByLabel(/Ordered keys/);
  await keys.fill("region_id, region_id");
  await expect(run).toBeDisabled();
  await keys.fill("region_id");
  await run.click();
  await expect(lab.getByText("Rollback verified")).toBeVisible();
  await expect(lab.getByRole("heading", { name: "With index" })).toBeVisible();
  for (const [name, width] of [
    ["desktop", 1440],
    ["mobile", 390],
  ] as const) {
    await lab.setViewportSize({ width, height: 960 });
    expect(
      await lab.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await lab.screenshot({
      path: `../evidence/screenshots/day-10-index-${name}.png`,
      fullPage: true,
    });
  }
  await lab
    .getByLabel(/Sandbox SELECT/)
    .fill("SELECT pg_sleep(2) FROM sandbox_subjects");
  await review.click();
  await expect(lab.getByRole("alert")).toContainText("eligible sandbox SELECT");
  await lab.goto("/scale-lab");
  lab.on("pageerror", (error) => pageErrors.push(error.message));
  lab.on("console", (msg) => {
    if (
      msg.type() === "error" &&
      !msg.text().includes("Failed to load resource")
    )
      pageErrors.push(msg.text());
  });
  await expect(lab.getByLabel("Sandbox SELECT")).toHaveValue(/region_id/);
  const scalePreview = lab.getByRole("button", { name: "Preview simulation" });
  const small = lab.getByLabel("1,000 rows", { exact: true });
  await small.uncheck();
  await expect(scalePreview).toBeDisabled();
  await small.check();
  await lab.getByLabel("Optional B-tree keys").fill("region_id");
  await scalePreview.focus();
  await lab.keyboard.press("Enter");
  const simulate = lab.getByRole("button", { name: "Start simulation" });
  await expect(simulate).toBeDisabled();
  await lab.getByLabel(/Replace dataset/).check();
  await simulate.click();
  await expect(lab.getByText("Simulation · completed")).toBeVisible({
    timeout: 12000,
  });
  await lab.getByText(/Inspect 10,000 rows/).click();
  await expect(
    lab.locator("details[open]").getByText("Rollback verified"),
  ).toBeVisible();
  await expect(
    lab.locator("details[open]").getByText(/Result checks matched/),
  ).toBeVisible();
  const link = lab.getByRole("link", { name: "Export JSON" });
  const download = lab.waitForEvent("download");
  await link.click();
  const file = await download;
  const data = JSON.parse(
    await (
      await import("node:fs/promises")
    ).readFile(await file.path(), "utf8"),
  );
  expect(
    data.results.map((x: { dataset: { total: number } }) => x.dataset.total),
  ).toEqual([1000, 10000]);
  expect(data.results[1].equivalent).toBe(true);
  expect(data.plan.query).not.toContain("42");
  for (const [name, width] of [
    ["desktop", 1440],
    ["mobile", 390],
  ] as const) {
    await lab.setViewportSize({ width, height: 960 });
    expect(
      await lab.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await lab.evaluate(() => window.scrollTo(0, 0));
    await lab.screenshot({
      path: `../evidence/screenshots/day-11-scale-${name}.png`,
      fullPage: true,
    });
  }
  await lab.getByLabel("Chart metric").selectOption("Shared reads");
  await lab.getByLabel(/Log₁₀/).check();
  await lab.getByLabel("Optional B-tree keys").fill("");
  await expect(link).toHaveCount(0);
  await scalePreview.click();
  await lab.getByLabel(/Replace dataset/).check();
  await simulate.click();
  await expect(lab.getByText("Simulation · completed")).toBeVisible();
  await expect(lab.getByRole("cell", { name: "baseline only" })).toHaveCount(2);
  await lab.close();
  page.once("dialog", (dialog) => void dialog.accept());
  const deletion = page.waitForResponse(`**/api/sandbox/${sandbox.sandbox_id}`);
  await page.getByRole("button", { name: "Delete this sandbox" }).click();
  expect((await deletion).status()).toBe(200);
  await expect(page.getByTestId("sandbox-state")).toHaveText("deleted");

  const retryPreview = page.waitForResponse("**/api/sandbox/preview");
  await page.getByRole("button", { name: "Preview compatibility" }).click();
  expect((await retryPreview).status()).toBe(200);
  await page.route("**/api/sandbox", (route) =>
    route.fulfill({
      status: 500,
      contentType: "application/json",
      body: JSON.stringify({
        code: "creation_failed",
        message: "Sandbox creation failed safely.",
      }),
    }),
  );
  const failedCreate = page.waitForResponse("**/api/sandbox");
  await page.getByRole("button", { name: "Create isolated sandbox" }).click();
  expect((await failedCreate).status()).toBe(500);
  await expect(page.getByRole("alert")).toContainText(
    "Sandbox creation failed safely.",
  );
  await expect(page.getByTestId("sandbox-state")).toHaveText("deleted");
  await page.unroute("**/api/sandbox");

  await page.goto("/database");
  await page.getByRole("button", { name: "Disconnect" }).click();
  await expect(page.getByText("Not verified")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Connect", exact: true }),
  ).toBeEnabled();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await button("Connect").click();
  await expect(button("Inspect app.orders")).toBeVisible();
  await button("Select operator profile").click();
  await expect(page.getByText("Existing application dev")).toBeVisible();
  page.once("dialog", (d) => d.accept());
  await button("Remove Verified test").click();
  await expect(page.getByText("Connection removed.")).toBeVisible();
  expect(sourceDigest()).toBe(before);
  expect(pageErrors).toEqual([]);
});

test("a legacy default rejection never suggests changing the source", async ({
  page,
}) => {
  await page.route("**/api/sandbox/preview", (route) =>
    route.fulfill({
      json: {
        source: "managed_demo",
        schema: "public",
        selected_tables: ["orders"],
        supported_tables: [],
        unsupported: [
          {
            table: "orders",
            object: "default id",
            reason: "Arbitrary defaults and expressions are not replayed.",
            action: "Exclude this table or remove the default.",
          },
        ],
        missing_dependencies: [],
        constraints: 0,
        indexes: 0,
        schema_bytes: 2,
        can_create: false,
        limitations: [],
      },
    }),
  );
  await page.goto("/lab");
  await page
    .getByLabel("Source tables")
    .getByLabel(/^orders/)
    .check();
  await page.getByRole("button", { name: "Preview compatibility" }).click();
  await expect(page.getByText(/Leave source defaults unchanged/)).toBeVisible();
  await expect(page.getByText(/remove the default/i)).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: "Create isolated sandbox" }),
  ).toBeDisabled();
});
