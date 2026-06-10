import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const backendTarget = "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    host: true,
    // Proxy API calls to the FastAPI backend on 127.0.0.1:8000.
    // Avoids conflict when Docker or another service occupies localhost:8000.
    proxy: {
      "/auth": backendTarget,
      "/chat": backendTarget,
      "/conversations": backendTarget,
      "/documents": backendTarget,
      "/files": backendTarget,
      "/agent": backendTarget,
      "/qa": backendTarget,
    },
  },
});
