import { createServer, normalizePath, type ViteDevServer } from "vite";
import { afterAll, beforeAll, expect, test } from "vitest";
import { serveAllowedFilesOnly } from "../../dev-server/allowed-files";

let server: ViteDevServer;

beforeAll(async () => {
  server = await createServer({
    configFile: false,
    optimizeDeps: { noDiscovery: true },
    plugins: [
      serveAllowedFilesOnly(),
      {
        name: "stop-before-vite",
        configureServer({ middlewares }) {
          middlewares.use(() => {});
        },
      },
    ],
    server: {
      // 「.」は、frontend/ 全体を公開する設定にしても、断る URL が変わらないことを確かめるため
      fs: { allow: [".", "index.html", "src", "node_modules", "../data"] },
      middlewareMode: true,
      proxy: { "/api": "http://127.0.0.1:8000" },
      watch: null,
      ws: false,
    },
  });
});

afterAll(() => server.close());

/** Vite に渡る URL を返す。断られたときは、応答の番号を返す */
function send(url: string) {
  const request = { url, headers: { host: "localhost" } };
  const response = {
    statusCode: 200,
    getHeader() {},
    setHeader() {},
    end() {},
  };
  server.middlewares(request, response);
  if (response.statusCode !== 200) {
    return response.statusCode;
  }
  return request.url;
}

/** frontend/ から見た場所を、絶対パスで指す URL にする */
function byFullPath(place: string) {
  return normalizePath(`/@fs/${server.config.root}/../${place}`);
}

test.each([
  "/index.html",
  "/src/main.tsx?t=1766500000000",
  "/node_modules/.vite/deps/react.js?v=1a2b3c4d",
  "/@vite/client",
  "/api/scans?next=/../",
  "/__open-in-editor?file=src%2Fmain.tsx%3A1",
])("画面に要るものは、そのまま渡す：%s", (url) => {
  expect(send(url)).toBe(url);
});

test("家のデータは、絶対パスで指しても渡す", () => {
  const url = `${byFullPath("data")}/scans/house%20a.spz`;
  expect(send(url)).toBe(url);
});

test.each([
  "/",
  "/scans/1?tab=/plan",
  "/package.json",
  "/src.txt",
  "/__open-in-editor/a",
])("公開する場所の中を指さない URL では、トップページを開く：%s", (url) => {
  expect(send(url)).toBe("/index.html");
});

test.each([
  "/src/../.env",
  "/src/%2e%2e/.env",
  "/src/..%2f.env",
  "/src/%252e%252e/.env",
  "/src/pages\\HomePage.tsx",
  "/src//main.tsx",
  "/src/main.tsx.",
  "/src/main.tsx%20",
  "/src/main.tsx%22",
  "/src/main.tsx:a",
  "/src/main.tsx%00",
  "/src/main.tsx%23a",
  "/src/main.tsx%3Fa",
  "/src/main.tsx?name=/a",
  "/src/main.tsx?name=%2Fa",
  "/src/main.tsx?t=1?name=/a",
  "/scans/100%",
])("どのファイルを指すかを言い切れない URL は断る：%s", (url) => {
  expect(send(url)).toBe(403);
});

test.each([
  "backend/.env",
  "uploads/properties/1/a",
  "data-old/house.spz",
  "data/../backend/.env",
])("公開する場所の外は、絶対パスで指しても断る：%s", (place) => {
  expect(send(`${byFullPath("")}${place}`)).toBe(403);
});
