import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  // Vite's default SPA fallback also rewrites missing scripts and styles.
  appType: "mpa",
  plugins: [
    react(),
    tailwindcss(),
    {
      name: "queryflight-document-navigation",
      configureServer(server) {
        return () => {
          server.middlewares.use((req, _res, next) => {
            const path = req.url?.split("?")[0] ?? "";
            const dest = req.headers["sec-fetch-dest"];
            if (
              req.method === "GET" &&
              req.headers.accept?.includes("text/html") &&
              (!dest || dest === "document") &&
              !path.includes(".") &&
              !/^\/(api|assets|static|docs|docs-assets|openapi|redoc)(\/|$)/i.test(path)
            ) {
              req.url = "/index.html";
            }
            next();
          });
        };
      },
    },
  ],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  server: {
    proxy: {
      // Preserve Host so the backend can enforce an exact match with Origin.
      "^/api(?:/|[?]|$)": { target: "http://127.0.0.1:8000", changeOrigin: false },
      "/docs": "http://127.0.0.1:8000",
      "/openapi.json": "http://127.0.0.1:8000",
    },
  },
});
