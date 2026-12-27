import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";

// Run only on a new disposable database-demo stack seeded by acceptance-store.sql.
const sql =
  "SELECT id, customer_id, amount FROM public.orders WHERE customer_id = 500";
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
function query(statement: string) {
  return fixture(
    "psql",
    "-XAt",
    "-U",
    "external_owner",
    "-d",
    "queryflight_external",
    "-v",
    "ON_ERROR_STOP=1",
    "-c",
    statement,
  );
}
function snapshot() {
  const digest = createHash("sha256");
  for (const table of ["customers", "products", "orders"]) {
    digest.update(
      query(`SELECT count(*),md5(string_agg(md5(row_to_json(t)::text),'' ORDER BY id))
      FROM public.${table} t`),
    );
    digest.update(
      query(`SELECT last_value,is_called FROM public.${table}_id_seq`),
    );
  }
  digest.update(
    fixture(
      "pg_dump",
      "-U",
      "external_owner",
      "-d",
      "queryflight_external",
      "-n",
      "public",
      "--schema-only",
    )
      .split("\n")
      .filter((l) => !l.startsWith("\\"))
      .join("\n"),
  );
  return digest.digest("hex");
}

test("verified TLS commerce source through sandbox, scaling and budgets", async ({
  page,
  baseURL,
}) => {
  expect(new URL(baseURL!).hostname).toMatch(/^(localhost|127\.0\.0\.1)$/);
  const before = snapshot();
  const original = JSON.parse(query("EXPLAIN (FORMAT JSON) " + sql))[0].Plan;
  const btn = (name: string) => page.getByRole("button", { name, exact: true });
  const field = (name: string) => page.getByLabel(name, { exact: true });
  const click = async (name: string, url: string) => {
    const response = page.waitForResponse(url);
    await btn(name).click();
    const r = await response;
    expect(r.status(), name).toBe(200);
    return r.json();
  };
  await page.goto("/database");
  await btn("Connect database").click();
  await field("Connection name").fill("Commerce QA");
  await field("Hostname").fill("external-db");
  await field("Port").fill("5432");
  await field("Database name").fill("queryflight_external");
  await field("Database username").fill("queryflight_reader");
  await page.getByRole("textbox", { name: "Permitted schemas" }).fill("public");
  await field("Database password").fill(
    fixture("printenv", "EXTERNAL_DATABASE__PASSWORD"),
  );
  await page
    .getByLabel(/Trusted CA certificate/)
    .fill(fixture("cat", "/run/external-ca/server.crt"));
  await page.getByLabel(/Allow restricted estimated plans/).check();
  await btn("Inspect destination").click();
  await page.getByLabel(/I authorize/).check();
  await click("Test and save", "**/api/setup/connections");
  await btn("Connect").click();
  for (const table of ["customers", "products", "orders"]) {
    await btn("Inspect public." + table).click();
    await expect(
      page.getByRole("heading", { name: "public." + table }),
    ).toBeVisible();
  }
  await expect(
    page.getByText("idx_orders_status_duplicate", { exact: true }),
  ).toBeVisible();
  await page.goto("/analyzer");
  await field("Database context").selectOption("external");
  await page.getByRole("textbox", { name: "SQL query" }).fill(sql);
  await btn("Analyze SQL").click();
  await expect(
    page.getByText(/SQL structure|Query structure|Statement type/i).first(),
  ).toBeVisible();
  const schema = await click("Analyze with schema", "**/api/database/analyze");
  const codes = schema.observations.map((item: { code: string }) => item.code);
  expect(codes.filter((c: string) => c === "foreign_key_review")).toHaveLength(
    2,
  );
  expect(codes.filter((c: string) => c === "matching_btree_keys")).toHaveLength(
    1,
  );
  await btn("Get estimated PostgreSQL plan").click();
  const estimate = await click("Get estimated plan", "**/api/plans/explain");
  expect(estimate.root_total_cost).toBe(original["Total Cost"]);
  expect(estimate.root_startup_cost).toBe(original["Startup Cost"]);
  expect(estimate.root_estimated_rows).toBe(original["Plan Rows"]);
  expect(estimate.root.node_type).toBe(original["Node Type"]);
  if (original.Plans?.[0]?.["Parallel Aware"])
    await expect(
      page.getByText("Parallel Seq Scan", { exact: true }),
    ).toBeVisible();
  expect(JSON.stringify(estimate.findings)).toContain("orders (customer_id)");
  console.log(
    "External estimates",
    estimate.root.node_type,
    estimate.root_estimated_rows,
    estimate.root_total_cost,
  );
  await page.goto("/lab");
  await field("Source context").selectOption("external");
  for (const table of ["customers", "products", "orders"])
    await page
      .getByLabel("Source tables")
      .getByLabel(new RegExp(table))
      .check();
  const preview = await click(
    "Preview compatibility",
    "**/api/sandbox/preview",
  );
  expect(preview.can_create, JSON.stringify(preview.unsupported)).toBe(true);
  expect(preview.supported_tables.sort()).toEqual([
    "customers",
    "orders",
    "products",
  ]);
  expect(preview.unsupported).toEqual([]);
  const defaults = preview.limitations.filter((note: string) =>
    /fresh sandbox identity|omits its/.test(note),
  );
  expect(defaults).toHaveLength(4);
  for (const table of ["customers", "orders", "products"]) {
    expect(defaults).toContainEqual(
      expect.stringContaining(table + ".id uses a fresh sandbox identity"),
    );
  }
  expect(defaults).toContainEqual(
    expect.stringContaining("customers.created_at omits its timestamp default"),
  );
  await expect(btn("Create isolated sandbox")).toBeEnabled();
  expect(preview.constraints).toBe(5);
  expect(preview.indexes).toBe(5);
  const sandbox = await click("Create isolated sandbox", "**/api/sandbox");
  expect(sandbox.state).toBe("ready");
  for (const [table, n] of [
    ["customers", 1000],
    ["products", 100],
    ["orders", 10000],
  ] as const)
    await page.getByLabel("Rows · " + table).fill(String(n));
  await btn("Preview generation").click();
  await btn("Generate dataset").click();
  await expect(page.getByText(/Verified dataset · 11100 rows/)).toBeVisible({
    timeout: 30000,
  });
  const lab = await page.context().newPage();
  await lab.goto("/experiments");
  await lab.getByLabel(/Sandbox SELECT/).fill(sql);
  await lab.getByRole("button", { name: "Review candidates" }).click();
  await expect(lab.getByLabel(/Ordered keys/)).toHaveValue("customer_id");
  await lab.getByRole("button", { name: "Run experiment" }).click();
  await expect(lab.getByText("Rollback verified")).toBeVisible({
    timeout: 20000,
  });
  await lab.goto("/scale-lab");
  await lab.getByLabel("Sandbox SELECT").fill(sql);
  await lab.getByLabel("Primary table").selectOption("orders");
  await lab.getByLabel("Index table").selectOption("orders");
  await lab.getByLabel("100,000 rows", { exact: true }).check();
  for (const n of ["1,000", "10,000", "100,000"])
    await lab
      .getByLabel("customers at " + n, { exact: true })
      .fill(n === "100,000" ? "10000" : "1000");
  const files: string[] = [];
  for (const key of ["customer_id", "", ""]) {
    await lab.getByLabel("Optional B-tree keys").fill(key);
    await lab.getByRole("button", { name: "Preview simulation" }).click();
    await lab.getByLabel(/Replace dataset/).check();
    await lab.getByRole("button", { name: "Start simulation" }).click();
    await expect(lab.getByText("Simulation · completed")).toBeVisible({
      timeout: 40000,
    });
    const download = lab.waitForEvent("download");
    await lab.getByRole("link", { name: "Export JSON" }).click();
    const path = await (await download).path();
    const report = JSON.parse(await readFile(path, "utf8"));
    expect(report.cleanup).toBe(true);
    expect(report.results).toHaveLength(3);
    for (const point of report.results) {
      expect(point.dataset.verified && point.cleanup).toBe(true);
      if (key) {
        expect(point.equivalent).toBe(true);
        expect(point.baseline.rows).toBeGreaterThan(0);
        console.log(
          "Paired",
          point.requested,
          point.baseline.rows,
          point.baseline.samples,
          point.experimental.samples,
          point.baseline.nodes[0].kind,
          point.experimental.nodes[0].kind,
        );
      }
    }
    if (!key) files.push(path);
  }
  await lab.goto("/baselines");
  for (const key of ["workload", "dataset", "environment", "revision"])
    await lab.getByLabel(key, { exact: true }).fill(key + "-commerce");
  for (const [i, slot] of ["baseline", "current"].entries()) {
    await lab.getByLabel("Import " + slot).setInputFiles(files[i]);
    await expect(
      lab.getByRole("button", { name: "Export " + slot, exact: true }),
    ).toBeVisible();
  }
  await lab.getByRole("checkbox", { name: /Scale execution median/ }).check();
  await lab.getByLabel("Scale execution median absolute").fill("1000");
  await lab.getByRole("button", { name: "Preview compatibility" }).click();
  await expect(
    lab.getByText("Compatible workloads", { exact: true }),
  ).toBeVisible();
  await lab.getByRole("button", { name: "Evaluate budget" }).click();
  await expect(lab.getByText("Gate · passed")).toBeVisible();
  await lab.close();
  page.once("dialog", (d) => d.accept());
  await btn("Delete this sandbox").click();
  await expect(page.getByTestId("sandbox-state")).toHaveText("deleted");
  await page.goto("/database");
  await btn("Select operator profile").click();
  page.once("dialog", (d) => d.accept());
  await btn("Remove Commerce QA").click();
  await expect(page.getByText("Connection removed.")).toBeVisible();
  const after = snapshot();
  expect(after).toBe(before);
  console.log(
    "Source schema, indexes, rows and sequences SHA-256",
    before,
    after,
  );
});
