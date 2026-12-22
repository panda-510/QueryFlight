import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";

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
  await label("Requests").fill("10001");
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
