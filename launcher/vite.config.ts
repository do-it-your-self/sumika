import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Rust のエラーを、画面から消さない
  clearScreen: false,
  server: {
    // src-tauri/tauri.conf.json の devUrl と同じ番号にする
    port: 1420,
    strictPort: true,
    watch: { ignored: ["**/src-tauri/**"] },
  },
});
