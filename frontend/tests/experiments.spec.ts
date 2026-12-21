import { expect, test } from "@playwright/test";

test("controlled experiment cancellation and storage failure", async ({
  page,
}) => {
  await page.route("**/api/sandbox/status", (route) =>
    route.fulfill({ json: { state: "ready", sandbox_id: "local" } }),
  );
  await page.route("**/api/sandbox/local/dataset", (route) =>
    route.fulfill({
      json: {
        state: "ready",
        verified: true,
        id: "fixture",
        sandbox_id: "local",
        total: 20,
        seed: 42,
        columns: { sandbox_subjects: { region_id: "integer" } },
      },
    }),
  );
  await page.route("**/api/experiments/candidates", (route) =>
    route.fulfill({
      json: [
        {
          table: "sandbox_subjects",
          columns: ["region_id"],
          predicates: [],
          overlap: [],
        },
      ],
    }),
  );
  const job = { state: "running", id: "one", phase: "index build" };
  await page.route("**/api/experiments/one", (route) =>
    route.fulfill({ json: job }),
  );
  await page.route("**/api/experiments/one/cancel", (route) =>
    route.fulfill({ json: { ...job, state: "cancelled", cleanup: true } }),
  );
  await page.route("**/api/experiments", (route) =>
    route.fulfill({ json: job }),
  );
  await page.goto("/experiments");
  await page.getByText("Review candidates").click();
  const run = page.getByRole("button", { name: "Run experiment" });
  await run.click();
  await expect(run).toBeDisabled();
  await page.getByText("Cancel experiment").click();
  await expect(page.getByText("Rollback verified")).toBeVisible();
  await page.route("**/api/experiments", (route) =>
    route.fulfill({
      json: { ...job, state: "failed", message: "Insufficient storage" },
    }),
  );
  await run.click();
  await expect(page.getByText(/Insufficient storage/)).toBeVisible();
});
