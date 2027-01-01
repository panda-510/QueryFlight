import { test, expect } from "@playwright/test";

test("controlled simulation budget, cancellation and recovery states", async ({
  page,
}) => {
  const base = "/api/simulations";
  const plan = {
    id: "test",
    sandbox_id: "one",
    scales: [1000, 10000].map((n) => ({
      requested: n,
      total: n,
      counts: { sales: n },
      estimate: 1234,
    })),
    query: "SELECT id FROM sales",
    parameters: {},
    total: 11000,
    executions: 8,
    suggestions: [],
    limits: { seconds: 900 },
    environment: {},
    warnings: [],
  };
  const job = {
    plan,
    state: "generating",
    current: 1000,
    results: [],
    elapsed: 1,
    generated: 200,
  };
  await page.route("**/api/sandbox/status", (r) =>
    r.fulfill({ json: { sandbox_id: "one", state: "ready" } }),
  );
  await page.route("**/api/sandbox/one", (r) =>
    r.fulfill({
      json: {
        sandbox_id: "one",
        tables: [{ name: "sales", columns: [{ name: "id" }] }],
      },
    }),
  );
  await page.route("**" + base + "/capabilities", (r) =>
    r.fulfill({ json: { scales: [1000, 10000] } }),
  );
  let refuse = true;
  await page.route("**" + base + "/preview", (r) =>
    refuse
      ? r.fulfill({
          status: 409,
          json: { message: "Scale exceeds combined storage budget." },
        })
      : r.fulfill({ json: plan }),
  );
  let stopped = false;
  let fail = false;
  await page.route("**" + base + "/test/start", (r) =>
    r.fulfill({
      json: fail
        ? { ...job, state: "recovery required", error: "Rollback unverified" }
        : job,
    }),
  );
  await page.route("**" + base + "/test", (r) =>
    r.fulfill({ json: stopped ? { ...job, state: "cancelled" } : job }),
  );
  await page.route("**" + base + "/test/cancel", (r) => {
    stopped = true;
    return r.fulfill({ json: { ...job, state: "cancelling" } });
  });
  await page.goto("/scale-lab");
  await page.getByLabel("Sandbox SELECT").fill("SELECT id FROM sales");
  const preview = page.getByText("Preview simulation");
  await preview.click();
  await expect(page.getByRole("alert")).toContainText("storage budget");
  refuse = false;
  await preview.click();
  const start = page.getByText("Start simulation");
  await start.click();
  await expect(page.getByText("200 rows staged")).toBeVisible();
  await expect(preview).toBeDisabled();
  await page.getByText("Cancel simulation").click();
  await expect(page.getByText("Simulation · cancelled")).toBeVisible();
  await expect(page.getByText(/Incomplete ·/)).toBeVisible();
  fail = true;
  await preview.click();
  await start.click();
  await expect(page.getByText("Simulation · recovery required")).toBeVisible();
  await expect(page.getByText("Inspect Performance Lab")).toBeVisible();
});
