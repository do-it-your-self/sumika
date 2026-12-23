import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";

const { SCAN_DATA_DIR = "../data" } = loadEnv("development", ".", "SCAN_");

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    strictPort: true,
    // 画面と API を同じアドレスに見せて、開発中に CORS の設定を要らなくする
    proxy: { "/api": "http://127.0.0.1:8000" },
    // 家のスキャンはリポジトリに入れないので、置き場所を開発サーバーに教える
    fs: { allow: [".", SCAN_DATA_DIR] },
  },
});
