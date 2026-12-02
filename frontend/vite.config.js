import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [vue(), tailwindcss()],
  server: {
    host: true,
    port: 5173,
    // Bind-mounted into the container from a Windows host — native fs
    // events don't cross that boundary reliably, so HMR needs polling.
    watch: {
      usePolling: true,
    },
  },
});
