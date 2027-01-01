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

test("invalid labels and budgets stay editable without submission", async ({
  page,
}) => {
  const posts: string[] = [];
  page.on("request", (request) => {
    if (
      request.method() === "POST" &&
      request.url().includes("/api/regressions/")
    )
      posts.push(request.url().split("/").at(-1)!);
  });
  const trace = await (
    await page.request.get("/api/runtime-demo/orders-eager")
  ).json();
  await page.goto("/baselines");
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  const field = (name: string) => page.getByLabel(name, { exact: true });
  const measurement = page.getByRole("combobox", { name: "Measurement" });
  await measurement.selectOption(trace.trace_id);
  await field("dataset").fill("   ");
  await field("environment").fill("dev");
  await field("revision").fill("bad label");
  await page.getByText("Public labels for new measurements").click();
  await button("Create baseline").click();
  await expect(field("workload")).toBeFocused();
  await expect(field("workload")).toHaveAccessibleDescription(
    "Enter the workload.",
  );
  await expect(field("dataset")).toHaveAttribute("aria-invalid", "true");
  await expect(field("revision")).toHaveAccessibleDescription(
    /Start with a letter/,
  );
  await expect(field("environment")).toHaveValue("dev");
  await expect(measurement).toHaveValue(trace.trace_id);
  await field("Policy ID").fill("  ");
  await button("Validate budget").click();
  await expect(field("Policy ID")).toBeFocused();
  await expect(page.getByText(/Enable a metric and mark/)).toBeVisible();
  await field("Policy ID").fill("qa-policy");
  await page.getByRole("checkbox", { name: /Error rate/ }).check();
  const absolute = field("Error rate absolute");
  const relative = field("Error rate relative");
  await button("Export budget").click();
  await expect(absolute).toBeFocused();
  await expect(relative).toHaveAccessibleDescription(
    /absolute limit or a regression limit/,
  );
  for (const bad of ["-1", "101", "1e999", "abc", " "]) {
    await absolute.fill(bad);
    await button("Validate budget").click();
    await expect(absolute).toHaveAccessibleDescription(/between 0 and 100/);
    await expect(absolute).toHaveValue(bad);
  }
  for (const bad of ["1e-999", "100.000000000000001"]) {
    await absolute.fill(bad);
    await button("Validate budget").click();
    await expect(absolute).toHaveAccessibleDescription(/without rounding/);
  }
  await absolute.fill("0.00");
  await field("Error rate tolerance").fill("2");
  await button("Validate budget").click();
  await expect(field("Error rate tolerance")).toBeFocused();
  await relative.fill("0");
  await expect(absolute).toHaveAttribute("aria-invalid", "false");
  expect(posts).toEqual([]);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await button("Validate budget").click();
  await expect(page.getByText("Budget valid.")).toBeVisible();
  expect(posts).toEqual(["budget"]);
  for (const k of ["workload", "dataset", "revision"]) await field(k).fill(k);
  await button("Create baseline").click();
  await expect(button("Export baseline")).toBeVisible();
  expect(posts).toEqual(["budget", "create"]);
  await page.reload();
  await expect(absolute).toHaveValue("0");
  await page.getByRole("checkbox", { name: /Error rate/ }).uncheck();
  await button("Validate budget").click();
  await expect(page.getByText(/Enable a metric and mark/)).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole("checkbox", { name: /Error rate/ }),
  ).not.toBeChecked();
  await expect(absolute).toHaveCount(0);
});
