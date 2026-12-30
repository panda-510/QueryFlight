import { expect, test, type Page } from "@playwright/test";

const routes = [
  "",
  "connections",
  "settings",
  "analyzer",
  "database",
  "collections",
  "benchmarks",
  "lab",
  "traces",
  "scale-lab",
  "experiments",
  "baselines",
];

function nav(page: Page, title: string) {
  return page
    .getByRole("navigation")
    .getByRole("link", { name: title, exact: true })
    .click();
}
async function storage(page: Page) {
  return page.evaluate(() =>
    JSON.stringify([localStorage, sessionStorage, history.state]),
  );
}

test("all routes share a dark default, responsive shell and accessible navigation", async ({
  page,
}, info) => {
  test.setTimeout(90000);
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.emulateMedia({ colorScheme: "light" });
  for (const route of routes) {
    await page.goto("/" + route);
    await expect(page.getByRole("main")).toHaveCount(1);
    await expect(page.locator("h1")).toBeVisible();
    await expect(page.locator("html")).toHaveCSS("color-scheme", "dark");
    await expect(page.locator("nav [aria-current=page]")).toHaveCount(1);
    await page.waitForLoadState("networkidle");
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      route,
    ).toBe(true);
    const light = await page
      .locator("main,section,fieldset,select,textarea,input,.cm-editor")
      .evaluateAll((nodes) =>
        nodes
          .filter(
            (el) =>
              getComputedStyle(el).backgroundColor === "rgb(255, 255, 255)",
          )
          .map((el) => el.tagName),
      );
    expect(light, route).toEqual([]);
    if (process.env.QF_CAPTURE_UI)
      await page.screenshot({
        path:
          "../evidence/day-16/" +
          (route || "overview") +
          "-" +
          info.project.name +
          ".png",
      });
  }
  await page.getByRole("button", { name: "Use light theme" }).click();
  await page.reload();
  await expect(page.locator("html")).toHaveCSS("color-scheme", "light");
  await nav(page, "SQL Analyzer");
  await expect(page.locator(".cm-editor")).toHaveClass(/cm-editor/);
  await page.getByRole("button", { name: "Use dark theme" }).click();
  await expect(page.locator(".cm-editor")).toHaveCSS(
    "background-color",
    "rgb(14, 21, 33)",
  );
  expect(errors).toEqual([]);
});

test("editor and trace filters resume without storing arbitrary SQL or search strings", async ({
  page,
}) => {
  await page.goto("/analyzer");
  await page.getByLabel("Synthetic examples").selectOption("1");
  await page.reload();
  const sql = page.locator(".cm-content");
  await expect(sql).toContainText("customer_id");
  await sql.click();
  await page.keyboard.press("ControlOrMeta+a");
  await page.keyboard.insertText("SELECT 'private-marker'");
  await nav(page, "Traces");
  await page.getByLabel("Endpoint search").fill("private-marker");
  await page.getByLabel("HTTP method").selectOption("GET");
  await page.getByLabel("Response status").fill("200");
  await page.getByRole("button", { name: "Apply filters" }).click();
  await nav(page, "SQL Analyzer");
  await expect(sql).toContainText("private-marker");
  expect(await storage(page)).not.toContain("private-marker");
  await nav(page, "Traces");
  await page.reload();
  await expect(page.getByLabel("HTTP method")).toHaveValue("GET");
  await expect(page.getByLabel("Response status")).toHaveValue("200");
  await expect(page.getByLabel("Endpoint search")).toHaveValue("");
});

test("workload resumes while secrets, headers and bodies are discarded", async ({
  page,
}) => {
  await page.goto("/benchmarks");
  const field = (name: string) => page.getByLabel(name, { exact: true });
  await field("Endpoint URL").fill("http://api-fixture:9090/ok");
  await field("Requests").fill("321");
  await field("Concurrency").fill("7");
  await page.getByRole("combobox", { name: "Method" }).selectOption("POST");
  await page
    .getByRole("combobox", { name: "Authentication" })
    .selectOption("bearer");
  for (const k of [
    "Runtime secret",
    "Custom headers",
    "Request body",
    "Query parameters",
  ])
    await field(k).fill("private-marker");
  expect(await storage(page)).not.toContain("private-marker");
  await nav(page, "Overview");
  await nav(page, "API Benchmark");
  await expect(field("Endpoint URL")).toHaveValue("http://api-fixture:9090/ok");
  for (const k of [
    "Runtime secret",
    "Custom headers",
    "Request body",
    "Query parameters",
  ])
    await expect(field(k)).toHaveValue("");
  await page.reload();
  await expect(field("Requests")).toHaveValue("321");
  await expect(field("Concurrency")).toHaveValue("7");
  await expect(field("Endpoint URL")).toHaveValue("");
  await expect(page.getByRole("combobox", { name: "Method" })).toHaveValue(
    "POST",
  );
  const privateData = await page.evaluate(async () => {
    const get = <T>(r: IDBRequest<T>) =>
      new Promise<T>((resolve, reject) => {
        r.onsuccess = () => resolve(r.result);
        r.onerror = () => reject(r.error);
      });
    const db = await get(indexedDB.open("queryflight"));
    const records = () => db.transaction("records").objectStore("records");
    const key = await get(records().get("key"));
    if (key.extractable) return true;
    for (const name of await get(records().getAllKeys())) {
      if (name === "key") continue;
      const { iv, data } = await get(records().get(name));
      const contents = await crypto.subtle.decrypt(
        {
          name: "AES-GCM",
          iv,
          additionalData: new TextEncoder().encode(String(name)),
        },
        key,
        data,
      );
      if (new TextDecoder().decode(contents).includes("private-marker"))
        return true;
    }
    db.close();
    return false;
  });
  expect(privateData).toBe(false);
  expect(await storage(page)).not.toContain("private-marker");
});

test("setup failure is specific and recovers without persisting a password", async ({
  page,
}) => {
  await page.route("**/api/setup/connections", (r) =>
    r.fulfill({ status: 503, body: "offline" }),
  );
  await page.goto("/database");
  const connect = page.getByRole("button", {
    name: "Connect database",
    exact: true,
  });
  await expect(
    page.getByRole("button", { name: "Retry connections" }),
  ).toBeEnabled();
  await expect(connect).toBeDisabled();
  await page.unroute("**/api/setup/connections");
  await page.getByRole("button", { name: "Retry connections" }).click();
  await connect.click();
  await page.getByLabel("Database password").fill("private-marker");
  expect(await storage(page)).not.toContain("private-marker");
  await page.getByRole("button", { name: "Cancel", exact: true }).click();
  await nav(page, "API Collections");
  await page.route("**/api/setup/targets/inspect", (r) =>
    r.fulfill({ status: 503, body: "unavailable" }),
  );
  await page.getByLabel("Target origin").fill("http://independent-api:9090");
  await page.getByRole("button", { name: "Inspect origin" }).click();
  await expect(page.getByRole("alert")).toContainText(
    "API authorization failed",
  );
  await page.unroute("**/api/setup/targets/inspect");
  await page.getByRole("button", { name: "Inspect origin" }).click();
  await expect(
    page.getByRole("button", { name: "Authorize origin" }),
  ).toBeVisible();
});

test("management actions reject a foreign origin before target inspection", async ({
  request,
}) => {
  const response = await request.post("/api/setup/targets/inspect", {
    data: { origin: "http://independent-api:9090" },
    headers: { "X-QueryFlight": "1", Origin: "https://untrusted.invalid" },
  });
  expect(response.status()).toBe(403);
  expect(await response.text()).toContain("local QueryFlight origin");
});

test("resume setup, manage saved templates and clear browser data", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: /Full instrumentation/ }).click();
  await expect(page.getByText(/collector.snapshot/)).toBeVisible();
  await page.getByRole("button", { name: "Skip setup" }).click();
  await page.reload();
  await page.getByRole("button", { name: "Resume setup" }).click();
  await expect(
    page.getByRole("button", { name: /Full instrumentation/ }),
  ).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: /API only/ }).click();
  await page.getByRole("link", { name: /Set up an API/ }).click();
  await expect(page.getByLabel(/OpenAPI JSON, YAML/)).toBeEnabled();
  await page
    .getByLabel(/OpenAPI JSON, YAML/)
    .setInputFiles("../examples/integration/openapi.json");
  await page.getByRole("checkbox", { name: /GET/ }).check();
  await page.getByRole("button", { name: "Import selected (1)" }).click();
  await expect(page.getByLabel("Search endpoints")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Search endpoints")).toBeVisible();
  await nav(page, "Connections");
  await page.reload();
  await expect(page.getByText(/1 operation/)).toBeVisible();
  await nav(page, "Settings");
  page.once("dialog", (d) => d.accept());
  const reloaded = page.waitForEvent("load");
  await page.getByRole("button", { name: "Clear browser workspace" }).click();
  await reloaded;
  await expect
    .poll(() => page.evaluate(() => localStorage.getItem("qf.guide")))
    .toBeNull();
  await nav(page, "Connections");
  await expect(page.getByText(/No templates saved/)).toBeVisible();
});

test("reject a damaged cache record and keep the app usable", async ({
  page,
}) => {
  await page.goto("/settings");
  await expect(page.locator("h1")).toBeVisible();
  await page.evaluate(async () => {
    await new Promise<void>((resolve, reject) => {
      const request = indexedDB.open("queryflight");
      request.onsuccess = () => {
        const db = request.result;
        const tx = db.transaction("records", "readwrite");
        tx.objectStore("records").put(
          { iv: new Uint8Array(12), data: new Uint8Array(16) },
          "collections",
        );
        tx.oncomplete = () => {
          db.close();
          resolve();
        };
        tx.onabort = () => reject(tx.error);
      };
    });
  });
  await page.reload();
  await expect(page.getByRole("alert")).toContainText(
    "storage unavailable or damaged",
  );
  await nav(page, "Connections");
  await expect(page.getByText(/No templates saved/)).toBeVisible();
});

test("Overview separates expired grants from current setup and recovers from unavailable status", async ({
  page,
}) => {
  const targets = "**/api/setup/targets";
  await page.route(targets, (route) =>
    route.fulfill({
      json: {
        targets: { "https://test.invalid": "192.0.2.1" },
        stale: ["https://test.invalid"],
      },
    }),
  );
  await page.goto("/");
  const snapshot = page.getByRole("region", { name: "Workspace snapshot" });
  await expect(snapshot).toContainText("0 approved · 1 expired");
  await expect(
    snapshot.getByRole("link", { name: /Review expired/ }),
  ).toHaveAttribute("href", "/collections");
  await page.unroute(targets);
  await page.route(targets, (route) => route.fulfill({ status: 503 }));
  await page.getByRole("button", { name: "Refresh status" }).click();
  await expect(snapshot).toContainText("Approvals unavailable");
  await expect(snapshot).not.toContainText("1 expired");
  await page.unroute(targets);
  await page.getByRole("button", { name: "Refresh status" }).click();
  await expect(snapshot).toContainText("approved ·");
  await expect(snapshot).toContainText("No saved HTTP measurements");
});

test("aborted IndexedDB clear warns and still resets preferences", async ({
  page,
}) => {
  await page.goto("/settings");
  const clear = page.getByRole("button", { name: "Clear browser workspace" });
  await expect(clear).toBeVisible();
  await page.evaluate(() => {
    localStorage.setItem("qf.clearTest", "1");
    sessionStorage.setItem("qf.clearTest", "1");
    sessionStorage.setItem("other", "1");
    const original = IDBObjectStore.prototype.clear;
    IDBObjectStore.prototype.clear = function () {
      const request = original.call(this);
      this.transaction.abort();
      return request;
    };
  });
  page.once("dialog", (d) => d.accept());
  await clear.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("alert")).toContainText(
    "Workspace clearing incomplete",
  );
  expect(
    await page.evaluate(() => [
      localStorage.getItem("qf.clearTest"),
      sessionStorage.getItem("qf.clearTest"),
      sessionStorage.getItem("other"),
    ]),
  ).toEqual([null, null, "1"]);
});
