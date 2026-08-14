import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: {
    // Vite's default dev-server bind is 127.0.0.1 only — unreachable from
    // outside the container. host: true binds 0.0.0.0, matching
    // docker-compose.yml's port mapping (5173:5173) so localhost:5173 on
    // the host machine actually reaches it.
    host: true,
    port: 5173,
    watch: {
      // The frontend source is bind-mounted (docker-compose.yml's
      // ./frontend:/app), and file-change events crossing Docker's
      // volume layer aren't always delivered as native filesystem
      // events, especially on macOS/Windows Docker Desktop. Polling is
      // slightly slower but works unconditionally, so hot-reload
      // doesn't silently stop working depending on the host OS.
      usePolling: true,
    },
  },
});
