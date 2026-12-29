import { expect, test } from "vitest";
import { download } from "../../src/house-viewer/download";

function streamOf(...chunks: number[][]) {
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(new Uint8Array(chunk));
      controller.close();
    },
  });
}

test("中身をそのまま受け取る", async () => {
  const response = new Response(streamOf([1, 2], [3, 4]));

  const file = await download(
    async () => response,
    new AbortController().signal,
  );

  expect([...new Uint8Array(file)]).toEqual([1, 2, 3, 4]);
});

test("サーバーがエラーを返したら、失敗にする", async () => {
  const response = new Response("not found", { status: 404 });

  await expect(
    download(async () => response, new AbortController().signal),
  ).rejects.toThrow("404");
});

test("中断したら、残りを待たずに終わる", async () => {
  const fetchEndless = async (signal: AbortSignal) => {
    const endless = new ReadableStream({
      start(controller) {
        controller.enqueue(new Uint8Array(1));
        signal.addEventListener("abort", () => controller.error(signal.reason));
      },
    });
    return new Response(endless);
  };
  const leaving = new AbortController();

  const downloading = download(fetchEndless, leaving.signal);
  leaving.abort(new Error("離れた"));

  await expect(downloading).rejects.toThrow("離れた");
});
