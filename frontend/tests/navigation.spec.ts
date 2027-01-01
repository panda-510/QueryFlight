import { expect, test } from "@playwright/test";

test("unknown document survives refresh and client history with a way home", async ({ page }, info) => {
  const missing = page.getByRole("heading", { name: "Page not found" });
  const home = page.getByRole("link", { name: "Return to overview" });
  // The Vite HTML transform serves the development shell with status 200.
  const status = process.env.QF_VITE_TEST ? 200 : 404;
  expect((await page.goto("/missing/deep?check=1"))?.status()).toBe(status);
  await expect(missing).toBeVisible();
  expect((await page.reload())?.status()).toBe(status);
  await expect(missing).toBeVisible();
  await expect(home).toBeVisible();
  if (process.env.QF_CAPTURE_404) {
    await page.screenshot({ path: `../evidence/day-18/ui/not-found-${info.project.name}.png`, fullPage: true });
  }
  await home.focus();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL("/");
  await expect(missing).toHaveCount(0);
  await page.goBack();
  await expect(missing).toBeVisible();
  await home.click();
  await expect(page).toHaveURL("/");
  expect((await page.reload())?.status()).toBe(200);
});

test("API, assets and unsupported methods retain their own errors", async ({ request }) => {
  const headers = { "X-QueryFlight": "1", Accept: "text/html" };
  const api = await request.get("/api/not-a-route", { headers });
  expect(api.status()).toBe(404);
  expect(await api.json()).toEqual({ detail: "Not Found" });
  for (const path of ["/assets/not-real.js", "/absent.css", "/static/missing"]) {
    const asset = await request.get(path, { headers });
    expect(asset.status()).toBe(404);
    expect(await asset.text()).not.toContain('id="root"');
  }
  expect((await request.post("/missing", { headers })).status()).toBe(404);
  expect((await request.post("/api/health/live", { headers })).status()).toBe(405);
});
