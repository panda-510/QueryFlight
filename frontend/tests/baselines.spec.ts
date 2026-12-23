import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";

test("review actual traces, import portable files and enforce budgets", async ({
  page,
}, info) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  const trace = async (mode: string) =>
    (await (await page.request.get("/api/runtime-demo/orders-" + mode)).json())
      .trace_id;
  const good = await trace("eager"),
    bad = await trace("lazy"),
    fixed = await trace("eager");
  await page.goto("/baselines");
  const btn = (name: string) => page.getByRole("button", { name, exact: true });
  const measurement = page.getByRole("combobox", { name: "Measurement" });
  for (const key of ["workload", "dataset", "environment", "revision"])
    await page.getByLabel(key, { exact: true }).fill(key + "-one");
  await measurement.selectOption(good);
  await btn("Create baseline").focus();
  await page.keyboard.press("Enter");
  await expect(btn("Export baseline")).toBeVisible();
  const file = page.waitForEvent("download");
  await btn("Export baseline").click();
  const original = await (await file).path();
  await measurement.selectOption(bad);
  await btn("Use current").click();
  await page.getByRole("checkbox", { name: /SQL queries/ }).check();
  await page.getByLabel("SQL queries absolute").fill("2");
  await btn("Preview compatibility").click();
  await expect(
    page.getByText("Compatible workloads", { exact: true }),
  ).toBeVisible();
  await btn("Evaluate budget").click();
  await expect(page.getByText("Gate · failed")).toBeVisible();
  const output = page.waitForEvent("download");
  await btn("Export report").click();
  const data = JSON.parse(await readFile(await (await output).path(), "utf8"));
  expect(data.metrics[0]).toMatchObject({
    baseline: 2,
    current: 6,
    delta: 4,
    state: "failed",
  });
  if (info.project.name === "mobile")
    await page.emulateMedia({ colorScheme: "dark" });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({
    path: "../evidence/screenshots/day-13-" + info.project.name + ".png",
    fullPage: true,
  });
  page.once("dialog", (d) => d.dismiss());
  await btn("Clear baseline").click();
  await expect(btn("Export baseline")).toBeVisible();
  page.once("dialog", (d) => d.accept());
  await page.getByLabel("Import baseline").setInputFiles(original);
  await expect(page.getByText("Gate · failed")).toHaveCount(0);
  await page.getByText("Public labels for new measurements").click();
  await measurement.selectOption(fixed);
  await btn("Use current").click();
  await expect(
    page.locator("p").filter({ hasText: /orders-five/ }),
  ).toHaveCount(2);
  await btn("Evaluate budget").click();
  await expect(page.getByText("Gate · passed")).toBeVisible();
  await page.getByRole("checkbox", { name: /P95 latency/ }).check();
  await page.getByLabel("P95 latency absolute").fill("100");
  await btn("Evaluate budget").click();
  await expect(page.getByText("Gate · inconclusive")).toBeVisible();
  await page
    .getByLabel("Import current")
    .setInputFiles("../examples/performance/baseline.json");
  await expect(
    page.locator("p").filter({ hasText: /fixture-gate/ }),
  ).toBeVisible();
  await btn("Evaluate budget").click();
  await expect(page.getByText("Gate · incompatible")).toBeVisible();
  await page
    .getByLabel("Import budget")
    .setInputFiles("../examples/performance/budget.json");
  await expect(page.getByLabel("Error rate absolute")).toHaveValue("0");
  expect(errors).toEqual([]);
});
