import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { fileURLToPath } from "node:url";
import { defineConfig, type Plugin } from "vite";

const DEV_ORIGIN = "http://127.0.0.1:5173";
const API_ORIGIN = "http://127.0.0.1:8000";

function validateDevelopmentProxyOrigin(): Plugin {
  return {
    name: "gow1-local-proxy-origin",
    configureServer(server) {
      server.middlewares.use((request, response, next) => {
        if (!request.url?.startsWith("/api/")) {
          next();
          return;
        }
        const origin = request.headers.origin;
        const safeOrigin =
          origin === DEV_ORIGIN ||
          (origin === undefined &&
            (request.method === "GET" || request.method === "HEAD"));
        if (!safeOrigin) {
          response.statusCode = 403;
          response.end("Origen de desarrollo no permitido.");
          return;
        }
        next();
      });
    },
  };
}

export default defineConfig({
  plugins: [react(), tailwindcss(), validateDevelopmentProxyOrigin()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": {
        target: API_ORIGIN,
        changeOrigin: true,
        ws: true,
        configure(proxy) {
          proxy.on("proxyReq", (proxyRequest, request) => {
            const token = request.headers["x-gow1-local-token"];
            if (token !== undefined) {
              proxyRequest.setHeader("X-GOW1-Local-Token", token);
            }
            proxyRequest.setHeader("origin", API_ORIGIN);
          });
          proxy.on("proxyReqWs", (proxyRequest, request) => {
            if (request.headers.origin !== DEV_ORIGIN) {
              proxyRequest.destroy(new Error("Origen WebSocket no permitido."));
              return;
            }
            proxyRequest.setHeader("origin", API_ORIGIN);
          });
        },
      },
    },
  },
  build: {
    outDir: fileURLToPath(
      new URL("../src/gow1_local_controller/web_static", import.meta.url),
    ),
    emptyOutDir: true,
  },
});
