import { defineConfig } from "vite";
import { fileURLToPath } from "node:url";

const client = fileURLToPath(new URL("./demo/client.js", import.meta.url));
export default defineConfig(({ mode }) => ({
  base: mode === "browser" ? "./" : "/",
  worker: { format: "es" },
  resolve: {
    alias: mode === "browser" ? [{ find: /^\.\/api$/, replacement: client }] : [],
  },
  server: { proxy: Object.fromEntries(
    ["/api", "/docs", "/healthz", "/openapi.json"].map(path => [path,"http://127.0.0.1:8000"])
  ) },
}));
