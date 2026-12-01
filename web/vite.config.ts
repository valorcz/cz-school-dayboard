import fs from "node:fs";
import path from "node:path";
import { svelte } from "@sveltejs/vite-plugin-svelte";
import { defineConfig, type Plugin } from "vite";

function serveLocalExport(): Plugin {
  const exportDir = path.resolve(import.meta.dirname, "../data/output/web");
  return {
    name: "serve-local-export",
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const cleanUrl = (req.url ?? "").split("?")[0];
        if (cleanUrl === "/data.json" || cleanUrl === "/school.ics") {
          const target = path.join(exportDir, cleanUrl.slice(1));
          if (fs.existsSync(target)) {
            res.setHeader(
              "Content-Type",
              cleanUrl.endsWith(".json")
                ? "application/json; charset=utf-8"
                : "text/calendar; charset=utf-8",
            );
            res.setHeader("Cache-Control", "no-store");
            res.end(fs.readFileSync(target));
            return;
          }
        }
        next();
      });
    },
  };
}

export default defineConfig({
  base: "./",
  plugins: [svelte(), serveLocalExport()],
  build: {
    outDir: "../data/output/web",
    emptyOutDir: false,
  },
});
