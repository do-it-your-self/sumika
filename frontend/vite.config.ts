import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";
import { serveAllowedFilesOnly } from "./dev-server/allowed-files.ts";
import { openInEditorOnlyFromThisPc } from "./dev-server/open-in-editor.ts";

const { BACKEND_PORT = "8000" } = loadEnv("development", ".", "BACKEND_");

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
    proxy: {
      "/api": {
        target: `http://127.0.0.1:${BACKEND_PORT}`,
        // どの機器から開いたかを API に伝える。ログインを飛ばせるのは、この PC だけにするため
        xfwd: true,
      },
    },
    fs: {
      // 画面に要るものだけを渡す。家のスキャンは、見てよい人かを確かめる API だけが渡す
      allow: ["index.html", "src", "node_modules"],
      // ファイルの場所を、プラグインが中身を作る前にも確かめる
      strict: "extended",
    },
  },
});
