/**
 * ファイルをダウンロードする。大きさが分かるときだけ、届いた割合（0 から 1 まで）を
 * 知らせる。signal で中断すると、残りは受け取らない。
 */
export async function download(
  url: string,
  signal: AbortSignal,
  onProgress: (progress: number) => void,
): Promise<ArrayBuffer> {
  const response = await fetch(url, { signal });
  if (!response.ok || !response.body) {
    throw new Error(`ダウンロードに失敗しました（HTTP ${response.status}）`);
  }

  const size = Number(response.headers.get("Content-Length"));
  let received = 0;
  const counting = new TransformStream<Uint8Array, Uint8Array>({
    transform(chunk, controller) {
      received += chunk.byteLength;
      if (size > 0) onProgress(received / size);
      controller.enqueue(chunk);
    },
  });
  return new Response(response.body.pipeThrough(counting)).arrayBuffer();
}
