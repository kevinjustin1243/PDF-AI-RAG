import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Frontend runs on :5173; the FastAPI backend on :8000 already allows
// this origin via CORS, so api.js talks to it directly.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { port: 5173 },
});
