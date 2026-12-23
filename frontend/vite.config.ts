import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";
import { serveAllowedFilesOnly } from "./dev-server/allowed-files.ts";
import { openInEditorOnlyFromThisPc } from "./dev-server/open-in-editor.ts";

const { SCAN_DATA_DIR = "../data", BACKEND_PORT = "8000" } = loadEnv(
  "development",
  ".",
  ["SCAN_", "BACKEND_"],
);

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    serveAllowedFilesOnly(),
    openInEditorOnlyFromThisPc(),
  ],
  server: {
    // 同じ LAN のスマートフォンなどからも開けるようにする。IPv6 は、LAN の外からも届くことがあるので使わない
    host: "0.0.0.0",
    port: 5173,
    strictPort: true,
    // 画面と API を同じアドレスに見せて、開発中に CORS の設定を要らなくする
    proxy: { "/api": `http://127.0.0.1:${BACKEND_PORT}` },
    fs: {
      // 画面に要るものだけを渡す。家のスキャンはリポジトリに入れないので、置き場所を開発サーバーに教える
      allow: ["index.html", "src", "node_modules", SCAN_DATA_DIR],
      // ファイルの場所を、プラグインが中身を作る前にも確かめる
      strict: "extended",
    },
  },
});
