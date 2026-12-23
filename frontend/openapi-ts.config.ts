import { defineConfig } from "@hey-api/openapi-ts";

// backend を起動してから npm run generate:api で作り直す
export default defineConfig({
  input: "http://127.0.0.1:8000/openapi.json",
  output: "src/api",
  plugins: [
    // API のアドレスを固定せず、画面と同じアドレスの /api に送る
    { name: "@hey-api/client-fetch", baseUrl: false },
    "@tanstack/react-query",
  ],
});
