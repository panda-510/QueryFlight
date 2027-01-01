import { copyFile, mkdir } from "node:fs/promises";

await mkdir("dist/docs", { recursive: true });
for (const file of [
  "swagger-ui-bundle.js",
  "swagger-ui.css",
  "favicon-32x32.png",
]) {
  await copyFile(`node_modules/swagger-ui-dist/${file}`, `dist/docs/${file}`);
}
