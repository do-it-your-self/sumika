import { afterEach, expect, test, vi } from "vitest";
import { client } from "../../src/api/client.gen";
import { fetchObjectSplats } from "../../src/object-splats/fetch-object-splats";

afterEach(() => vi.unstubAllGlobals());

function answerWithUrl() {
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async () =>
      Response.json({ url: "https://bucket.example/a.bin", object_number: 2 }),
  });
}

test("S3 にあるときは、ファイルから、その物の粒を探す", async () => {
  answerWithUrl();
  // 512 番の粒の後ろに 0 番の粒が並ぶと、またがった所が 2 番と同じバイトになる
  const file = new Uint16Array([2, 512, 0, 258, 2, 2]);
  vi.stubGlobal("fetch", async () => new Response(file));

  expect(await fetchObjectSplats(12)).toEqual([0, 4, 5]);
});

test("ファイルを読めなければ、失敗にする", async () => {
  answerWithUrl();
  vi.stubGlobal("fetch", async () => new Response("", { status: 403 }));

  await expect(fetchObjectSplats(12)).rejects.toThrow("403");
});
