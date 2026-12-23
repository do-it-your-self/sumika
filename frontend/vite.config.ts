import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";

const { SCAN_DATA_DIR = "../data", BACKEND_PORT = "8000" } = loadEnv(
  "development",
  ".",
  ["SCAN_", "BACKEND_"],
);

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // 同じ LAN のスマートフォンなどからも開けるようにする
    host: true,
    port: 5173,
    strictPort: true,
    // 画面と API を同じアドレスに見せて、開発中に CORS の設定を要らなくする
    proxy: { "/api": `http://127.0.0.1:${BACKEND_PORT}` },
    // 家のスキャンはリポジトリに入れないので、置き場所を開発サーバーに教える
    fs: { allow: [".", SCAN_DATA_DIR] },
  },
});
