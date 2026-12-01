import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// ngrok points at THIS dev server (port 5173). The API lives on port 8000 and is
// reached through the proxy below, so the browser only ever talks to one origin.
const backend = 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    allowedHosts: true, // dev only: lets the ngrok hostname through
    proxy: {
      '/api': backend,
      '/auth': backend,
      '/health': backend,
      '/media': backend, // uploaded photos (Instagram fetches these through ngrok)
      '/webhooks': backend,
    },
  },
})
