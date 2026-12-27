import { afterEach, expect, test, vi } from "vitest";
import { client } from "../../src/api/client.gen";
import { fetchSplat } from "../../src/viewing/fetch-splat";

afterEach(() => vi.unstubAllGlobals());

test("S3 にあるときは、読むたびに新しい URL を聞き、ログインの情報を付けずに読む", async () => {
  let asked = 0;
  client.setConfig({
    baseUrl: "http://localhost",
    auth: "token",
    fetch: async () => {
      asked += 1;
      return Response.json({ url: `https://bucket.example/a.sog?${asked}` });
    },
  });
  const fetchFile = vi.fn(
    async (_url: string, _options: RequestInit) => new Response("家"),
  );
  vi.stubGlobal("fetch", fetchFile);
  const { signal } = new AbortController();

  await fetchSplat(7, signal);
  const response = await fetchSplat(7, signal);

  expect(await response.text()).toBe("家");
  expect(fetchFile.mock.calls).toEqual([
    ["https://bucket.example/a.sog?1", { signal }],
    ["https://bucket.example/a.sog?2", { signal }],
  ]);
});
