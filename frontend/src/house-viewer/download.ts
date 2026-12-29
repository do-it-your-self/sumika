/** ファイルを受け取り始める。signal で中断できる。 */
export type FetchFile = (signal: AbortSignal) => Promise<Response>;

/** ファイルをダウンロードする。signal で中断すると、残りは受け取らない。 */
export async function download(
  fetchFile: FetchFile,
  signal: AbortSignal,
): Promise<ArrayBuffer> {
  const response = await fetchFile(signal);
  if (!response.ok || !response.body) {
    throw new Error(`ダウンロードに失敗しました（HTTP ${response.status}）`);
  }
  return response.arrayBuffer();
}
