import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";

test.describe.configure({ mode: "default" });

test("manual HTTP benchmark against the uninstrumented fixture", async ({
  page,
}) => {
  test.setTimeout(60000);
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error" && !m.text().includes("Failed to load resource"))
      errors.push(m.text());
  });
  await page.goto("/benchmarks");
  const label = (name: string) => page.getByLabel(name, { exact: true });
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  const url = label("Endpoint URL");
  const preview = button("Validate and preview");
  const start = button("Start benchmark");
  await expect(preview).toBeDisabled();
  await url.fill("http://unauthorized.invalid/ok");
  await preview.click();
  await expect(page.getByRole("alert")).toContainText("not registered");
  await label("Display name").fill("Independent fixture");
  await label("Public endpoint ID").fill("item-create");
  await page.getByRole("combobox", { name: "Method" }).selectOption("POST");
  await url.fill("http://api-fixture:9090/items/{id}");
  await label("Path parameters").fill('{"id":"7"}');
  await label("Query parameters").fill('{"page":"2","ms":"35"}');
  await label("Custom headers").fill('{"X-Case":"ok"}');
  await page
    .getByRole("combobox", { name: "Authentication" })
    .selectOption("bearer");
  await label("Runtime secret").fill("synthetic");
  await label("Request body").fill('{"item":7}');
  await label("Expected status codes").fill("201");
  await label("Requests").fill("1000001");
  await preview.click();
  await expect(page.getByRole("alert")).toContainText("count");
  await label("Requests").fill("30");
  await label("Concurrency").fill("2");
  await label("Warm-up requests").fill("2");
  await label("Rate cap (req/s)").fill("12");
  await preview.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByText(/Registered origin/)).toBeVisible();
  await expect(start).toBeDisabled();
  await page.getByRole("checkbox").check();
  await start.click();
  await expect(page.getByText(/Benchmark · running/)).toBeVisible();
  await expect(page.getByRole("progressbar")).toBeVisible();
  await expect(page.getByText(/Benchmark · completed/)).toBeVisible({
    timeout: 12000,
  });
  await expect(page.getByText(/201 × 30/)).toBeVisible();
  await expect(page.getByText("p99", { exact: true })).toBeVisible();
  await expect(label("Runtime secret")).toHaveCount(0);
  const download = page.waitForEvent("download");
  await page.getByText("Export JSON").click();
  const data = await readFile(await (await download).path(), "utf8");
  expect(data).not.toContain("synthetic");
  expect(data).not.toContain("X-Case");
  const { measured, warmup } = JSON.parse(data);
  expect(measured.successful).toBe(30);
  expect(warmup.completed).toBe(2);
  expect(measured.peak).toBeLessThanOrEqual(2);
  expect(measured.latency_ms.p99).toBeGreaterThan(0);
  expect(measured.series.length).toBeGreaterThan(1);
  for (const [name, width, colorScheme] of [
    ["desktop", 1440, "light"],
    ["mobile", 390, "dark"],
  ] as const) {
    await page.setViewportSize({ width, height: 960 });
    await page.emulateMedia({ colorScheme });
    await page.evaluate(() => window.scrollTo(0, 0));
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await page.screenshot({
      path: `../evidence/screenshots/day-12-http-${name}.png`,
      fullPage: true,
    });
  }
  await page.reload();
  await button("Check last benchmark").click();
  await expect(page.getByText(/Benchmark · completed/)).toBeVisible();
  await expect(page.getByText(/201 × 30/)).toBeVisible();
  await label("Chart metric").selectOption("p50");
  await page.getByText("Interval data").click();
  await expect(page.getByRole("table")).toBeVisible();
  await button("New benchmark").click();
  await page.getByRole("combobox", { name: "Method" }).selectOption("GET");
  await url.fill("http://api-fixture:9090/ok");
  await label("Query parameters").fill('{"ms":"500"}');
  await preview.click();
  await start.click();
  await expect(page.getByText(/Benchmark · running/)).toBeVisible();
  await button("Cancel benchmark").click();
  await expect(page.getByText(/Benchmark · cancelled/)).toBeVisible();
  await button("New benchmark").click();
  await url.fill("http://api-fixture:9090/ok");
  await label("Overall timeout (s)").fill("0.2");
  await label("Query parameters").fill('{"ms":"500"}');
  await preview.click();
  await start.click();
  await expect(page.getByText(/Benchmark · failed.*deadline/)).toBeVisible();
  expect(errors).toEqual([]);
});

test("authorize, import, benchmark and gate an independent service", async ({
  page,
}) => {
  test.setTimeout(60000);
  page.setDefaultTimeout(7000);
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error" && !m.text().includes("Failed to load resource"))
      errors.push(m.text());
  });
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  const label = (name: string) => page.getByLabel(name, { exact: true });
  const origin = "http://independent-api:9090";
  const save = async (name: string) => {
    const event = page.waitForEvent("download");
    await page.getByText(name, { exact: true }).click();
    return (await event).path();
  };
  await page.goto("/");
  await page.getByRole("link", { name: "Import APIs", exact: true }).click();
  await label("Target origin").fill("http://sandbox-db:5432");
  await button("Inspect origin").click();
  await expect(page.getByRole("alert")).toBeVisible();
  await label("Target origin").fill(origin);
  await button("Inspect origin").focus();
  await page.keyboard.press("Enter");
  page.once("dialog", (d) => d.accept());
  await button("Authorize origin").click();
  await expect(page.getByText("Origin authorized.")).toBeVisible();
  await label("Specification URL").fill(origin + "/openapi.json");
  await button("Preview URL").click();
  await expect(page.getByText(/2 discovered/)).toBeVisible();
  for (const file of ["openapi.json", "openapi.yaml", "postman.json"]) {
    const preview = page.waitForResponse("**/api/setup/import");
    await page
      .getByLabel(/OpenAPI JSON, YAML/)
      .setInputFiles("../examples/integration/" + file);
    expect((await preview).ok()).toBeTruthy();
    await expect(page.getByText(/2 discovered/)).toBeVisible();
  }
  await page.getByRole("checkbox", { name: /POST/ }).check();
  await page.getByRole("checkbox", { name: /GET/ }).check();
  await button("Import selected (2)").click();
  await label("Search endpoints").fill("Create");
  await page
    .getByRole("combobox", { name: /Filter method/ })
    .selectOption("POST");
  const open = () =>
    page.getByRole("button", { name: /POST.*Items.*Create item/ }).click();
  await open();
  await label("Public workload ID").fill("item-v1");
  await button("Configure benchmark").click();
  await expect(page.getByRole("alert")).toContainText("Resolve the base URL");
  await label("Application base URL").fill(origin);
  for (const [name, width, colorScheme] of [
    ["desktop", 1440, "light"],
    ["mobile", 390, "dark"],
  ] as const) {
    await page.setViewportSize({ width, height: 960 });
    await page.emulateMedia({ colorScheme });
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({
      path: "../evidence/screenshots/day-14-collection-" + name + ".png",
      fullPage: true,
    });
  }
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.emulateMedia({ colorScheme: "light" });
  const benchmark = async (cancel = false) => {
    await button("Configure benchmark").click();
    await expect(label("Endpoint URL")).toHaveValue(origin + "/items/{id}");
    await expect(page.getByText(/Replace unresolved/)).toBeVisible();
    await expect(button("Validate and preview")).toBeDisabled();
    await page
      .getByRole("textbox", { name: "Path parameters", exact: true })
      .fill('{"id":"7"}');
    await page
      .getByRole("textbox", { name: "Query parameters", exact: true })
      .fill('{"page":"2","ms":"35"}');
    await page
      .getByRole("textbox", { name: "Custom headers", exact: true })
      .fill('{"X-Case":"ok"}');
    if (cancel) {
      await label("Runtime secret").fill("synthetic");
      await label("Endpoint URL").fill("http://other.invalid/ok");
      await expect(label("Runtime secret")).toHaveValue("");
      await expect(
        page.getByRole("textbox", { name: "Custom headers" }),
      ).toHaveValue("");
      await label("Endpoint URL").fill(origin + "/items/{id}");
      await page
        .getByRole("textbox", { name: "Path parameters" })
        .fill('{"id":"7"}');
      await page
        .getByRole("textbox", { name: "Query parameters" })
        .fill('{"page":"2","ms":"35"}');
      await page
        .getByRole("textbox", { name: "Custom headers" })
        .fill('{"X-Case":"ok"}');
    }
    await label("Runtime secret").fill("synthetic");
    await page
      .getByRole("textbox", { name: "Request body", exact: true })
      .fill('{"item":7}');
    await page
      .getByRole("textbox", { name: "Expected status codes", exact: true })
      .fill("201");
    await label("Requests").fill(cancel ? "100" : "30");
    await label("Concurrency").fill("2");
    await button("Validate and preview").click();
    await page.getByRole("checkbox").check();
    await button("Start benchmark").click();
    if (cancel) {
      await button("Cancel benchmark").click();
      await expect(page.getByText("Benchmark · cancelled")).toBeVisible();
      return;
    }
    await expect(page.getByText("Benchmark · completed")).toBeVisible();
    const run = JSON.parse(await readFile(await save("Export JSON"), "utf8"));
    expect(run.measured.statuses).toEqual({ "201": 30 });
    for (const k of ["p50", "p90", "p95", "p99"])
      expect(run.measured.latency_ms[k]).toBeGreaterThan(0);
    await page.getByRole("link", { name: "Compare in Baselines" }).click();
    for (const key of ["workload", "dataset", "environment", "revision"])
      await page.getByLabel(key, { exact: true }).fill("item-v1");
  };
  await benchmark();
  await button("Create baseline").click();
  const baseline = await save("Export baseline");
  async function repeat() {
    await page.getByRole("link", { name: "API Collections" }).click();
    await expect(label("Search endpoints")).toHaveValue("Create");
    await expect(label("Public workload ID")).toHaveValue("item-v1");
    await expect(label("Application base URL")).toHaveValue(origin);
    await open();
    await label("Application base URL").fill(origin);
    await label("Public workload ID").fill("item-v1");
  }
  await repeat();
  await benchmark();
  await button("Use current").click();
  await expect(button("Export current")).toBeVisible();
  page.once("dialog", (d) => d.accept());
  await label("Import baseline").setInputFiles(baseline);
  await page.getByRole("checkbox", { name: /Error rate/ }).check();
  await label("Error rate absolute").fill("0");
  await button("Evaluate budget").click();
  await expect(page.getByText("Gate · passed")).toBeVisible();
  const report = await readFile(await save("Export report"), "utf8");
  expect(report).not.toContain("synthetic");
  expect(JSON.parse(report).current.result_id).not.toBe(
    JSON.parse(report).baseline.result_id,
  );
  if (process.env.QF_CAPTURE_IMPORT === "1") {
    const { writeFile } = await import("node:fs/promises");
    await writeFile("../evidence/day-14-import.json", report + "\n", {
      flag: "wx",
    });
  }
  await repeat();
  await benchmark(true);
  await page.getByRole("link", { name: "API Collections" }).click();
  page.once("dialog", (d) => d.accept());
  await page
    .getByText(origin + " →", { exact: false })
    .locator("..")
    .getByRole("button", { name: "Revoke", exact: true })
    .click();
  await expect(page.getByText("Authorization revoked.")).toBeVisible();
  expect(errors).toEqual([]);
});

test("large workload reattaches without restarting and 429s never inflate goodput", async ({
  page,
}) => {
  test.setTimeout(60000);
  let starts = 0;
  page.on("request", (r) => {
    if (r.url().endsWith("/start")) starts++;
  });
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  const label = (name: string) => page.getByLabel(name, { exact: true });
  const run = async () => {
    await button("Validate and preview").click();
    await expect(button("Start benchmark")).toBeDisabled();
    await page.getByRole("checkbox").check();
    await button("Start benchmark").click();
    await expect(page.getByText(/Benchmark · running/)).toBeVisible();
  };
  await page.goto("/benchmarks");
  await page
    .getByRole("combobox", { name: "Workload preset", exact: true })
    .selectOption("4");
  await expect(label("Requests")).toHaveValue("1000000");
  await page.reload();
  await expect(label("Requests")).toHaveValue("1000000");
  await expect(label("Rate cap (req/s)")).toHaveValue("200");
  await label("Endpoint URL").fill("http://api-fixture:9090/ok");
  await run();
  await page
    .getByRole("navigation")
    .getByText("Connections", { exact: true })
    .click();
  await page
    .getByRole("navigation")
    .getByText("API Benchmark", { exact: true })
    .click();
  await expect(button("Cancel benchmark")).toBeVisible();
  await page.reload();
  await expect(page.getByText(/Estimated time left/)).toBeVisible();
  await expect(label("Chart metric")).toBeVisible();
  await label("Chart metric").selectOption("failed_rps");
  expect(starts).toBe(1);
  await button("Cancel benchmark").click();
  await expect(page.getByText(/Benchmark · cancelled/)).toBeVisible();
  await button("New benchmark").click();
  await page
    .getByRole("combobox", { name: "Workload preset", exact: true })
    .selectOption("0");
  await label("Requests").fill("20");
  await label("Endpoint URL").fill("http://api-fixture:9090/limited");
  await button("Validate and preview").click();
  await button("Start benchmark").click();
  await expect(page.getByText(/Benchmark · completed/)).toBeVisible({
    timeout: 10000,
  });
  expect(starts).toBe(2);
  await expect(page.getByText("High rate limiting")).toBeVisible();
  await expect(page.getByText(/Retry-After present on 20/)).toBeVisible();
  await expect(
    page.getByText("Goodput · successful/s").locator(".."),
  ).toContainText("0.00");
  for (const [name, width] of [
    ["desktop", 1440],
    ["mobile", 390],
  ] as const) {
    await page.setViewportSize({ width, height: 960 });
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBeTruthy();
    if (process.env.QF_CAPTURE_17)
      await page.screenshot({
        path: "../evidence/day-17/rate-limit-" + name + ".png",
        fullPage: true,
      });
  }
});

test("single request clears warm-ups and requires a separate write confirmation", async ({
  page,
}) => {
  await page.goto("/benchmarks");
  const label = (name: string) => page.getByLabel(name, { exact: true });
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await page
    .getByRole("combobox", { name: "Method", exact: true })
    .selectOption("POST");
  await label("Endpoint URL").fill("http://api-fixture:9090/ok");
  await label("Warm-up requests").fill("3");
  await page
    .getByRole("combobox", { name: "Workload preset", exact: true })
    .selectOption("5");
  await expect(label("Requests")).toHaveValue("1");
  await expect(label("Warm-up requests")).toHaveValue("0");
  await expect(label("Concurrency")).toHaveValue("1");
  await page
    .getByRole("textbox", { name: "Request body", exact: true })
    .fill('{"label":"{{unknown}}"}');
  await expect(button("Validate and preview")).toBeDisabled();
  const body = page.getByRole("textbox", { name: "Request body", exact: true });
  const invalid = '{"item":{{qf:sequence}}}';
  await body.fill(invalid);
  await button("Validate and preview").click();
  await expect(page.getByRole("alert")).toContainText("inside a quoted string");
  await expect(body).toHaveValue(invalid);
  await expect(button("Start benchmark")).toHaveCount(0);
  await page
    .getByRole("textbox", { name: "Request body", exact: true })
    .fill('{"label":"test-{{qf:sequence}}"}');
  for (const width of [390, 1440]) {
    await page.setViewportSize({ width, height: 960 });
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    if (process.env.QF_CAPTURE_17)
      await page.screenshot({
        path: `../evidence/day-17/single-${width}.png`,
        fullPage: true,
      });
  }
  await page
    .getByRole("combobox", { name: "Authentication", exact: true })
    .selectOption("bearer");
  await label("Runtime secret").fill("private-marker");
  await page
    .getByRole("textbox", { name: "Request body", exact: true })
    .fill('{"label":"private-marker-{{qf:sequence}}"}');
  await button("Validate and preview").focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("checkbox")).toBeVisible();
  await expect(button("Start benchmark")).toBeDisabled();
  await page.getByRole("checkbox").check();
  await button("Start benchmark").click();
  await expect(page.getByText(/Benchmark · completed/)).toBeVisible();
  const event = page.waitForEvent("download");
  await page.getByText("Export JSON").click();
  const data = await readFile(await (await event).path(), "utf8");
  expect(data).not.toContain("private-marker");
  const report = JSON.parse(data);
  expect(report.measured.successful).toBe(1);
  expect(report.warmup.started).toBe(0);
  await page.reload();
  await expect(
    page.getByRole("textbox", { name: "Request body", exact: true }),
  ).toHaveValue("");
  const auth = page.getByRole("combobox", {
    name: "Authentication",
    exact: true,
  });
  await expect(auth).toHaveValue("none");
  await auth.selectOption("bearer");
  await expect(label("Runtime secret")).toHaveValue("");
  expect(
    await page.evaluate(() =>
      JSON.stringify([localStorage, sessionStorage, history.state]),
    ),
  ).not.toContain("private-marker");
});

test("HTTP failure guidance and saved run handoff use the selected measurement", async ({
  page,
}) => {
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await page.goto("/benchmarks");
  for (const [route, expected] of [
    ["error", "HTTP 5xx responses"],
    ["disconnect", "network errors."],
    ["ok", "The client deadline"],
  ]) {
    await page
      .getByLabel("Endpoint URL", { exact: true })
      .fill("http://api-fixture:9090/" + route);
    await page.getByLabel("Requests", { exact: true }).fill("2");
    if (route === "ok") {
      await page
        .getByLabel("Request timeout (s)", { exact: true })
        .fill("0.05");
      await page
        .getByLabel("Query parameters", { exact: true })
        .fill('{"ms":"300"}');
    }
    await button("Validate and preview").click();
    await button("Start benchmark").click();
    await expect(page.getByText(/Benchmark · completed/)).toBeVisible();
    await expect(page.getByText(expected)).toBeVisible();
    await expect(
      page.getByText(/Failures reduce useful throughput/),
    ).toBeVisible();
    if (route !== "ok") await button("New benchmark").click();
  }
  await page.goto("/");
  const snapshot = page.getByRole("region", { name: "Workspace snapshot" });
  const saved = snapshot.getByRole("link", { name: /0 of 2 succeeded/ });
  await expect(saved).toHaveCount(3);
  await saved.last().click();
  await expect(page.locator("#measurements")).toBeInViewport();
  await expect(page.getByText(/Selected run/)).toContainText("HTTP 503 × 2");
  await expect(page.getByRole("combobox", { name: "Measurement" })).toHaveValue(
    /^saved-/,
  );
});

test("a late cancellation keeps the displayed result selected after another client finishes", async ({
  page,
}) => {
  const base = "/api/benchmarks";
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  const completed = async (url: string) =>
    expect
      .poll(async () => (await (await page.request.get(url)).json()).state)
      .toBe("completed");
  await page.goto("/benchmarks");
  await page
    .getByLabel("Endpoint URL", { exact: true })
    .fill("http://api-fixture:9090/ok");
  await page.getByLabel("Requests", { exact: true }).fill("1");
  await page
    .getByLabel("Query parameters", { exact: true })
    .fill('{"ms":"1000"}');
  await button("Validate and preview").click();
  await page.route("**/api/benchmarks/*/cancel", async (route) => {
    await completed(
      route
        .request()
        .url()
        .replace(/\/cancel$/, ""),
    );
    await route.continue();
  });
  const start = page.waitForResponse("**/api/benchmarks/*/start");
  await button("Start benchmark").click();
  const displayed = (await (await start).json()).id;
  await button("Cancel benchmark").click();
  await expect(page.getByText(/Benchmark · completed/)).toBeVisible();
  const headers = { "X-QueryFlight": "1" };
  const next = await page.request.post(base + "/preview", {
    headers,
    data: {
      endpoint: {
        name: "Other",
        id: "other",
        url: "http://api-fixture:9090/ok",
      },
      requests: 1,
    },
  });
  const path = base + "/" + (await next.json()).id;
  expect(
    (await page.request.post(path + "/start", { headers, data: {} })).status(),
  ).toBe(202);
  await completed(path);
  await page.getByRole("link", { name: "Compare in Baselines" }).click();
  await expect(page.getByRole("combobox", { name: "Measurement" })).toHaveValue(
    "saved-" + displayed,
  );
});
