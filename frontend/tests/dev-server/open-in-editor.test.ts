import { createServer, type ViteDevServer } from "vite";
import { afterAll, beforeAll, expect, test } from "vitest";
import { openInEditorOnlyFromThisPc } from "../../dev-server/open-in-editor";

let server: ViteDevServer;

beforeAll(async () => {
  server = await createServer({
    configFile: false,
    optimizeDeps: { noDiscovery: true },
    plugins: [openInEditorOnlyFromThisPc()],
    server: { middlewareMode: true, watch: null, ws: false },
  });
});

afterAll(() => server.close());

/** 開くファイルを書かずに呼ぶ。エディターを開く処理まで届くと、何も開かずに 500 を返す */
function callFrom(remoteAddress: string) {
  const request = { url: "/__open-in-editor", headers: { host: "localhost" } };
  const response = {
    socket: { remoteAddress },
    statusCode: 200,
    getHeader() {},
    setHeader() {},
    end() {},
  };
  server.middlewares(request, response);
  return response.statusCode;
}

test("この PC からは、エディターを開く処理に届く", () => {
  expect(callFrom("127.0.0.1")).toBe(500);
});

test("ほかの機器からは断る", () => {
  expect(callFrom("192.0.2.1")).toBe(403);
});
