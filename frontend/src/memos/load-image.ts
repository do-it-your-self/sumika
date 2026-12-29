/** 保存する画像の、長い辺の画素数。紙の幅の 2 倍より少し大きい */
const MAX_SIDE = 1024;

/** 画像のファイルを、紙に貼る JPEG（base64）と縦横の比にする。開けない画像は失敗する。 */
export async function loadImage(
  file: Blob,
): Promise<{ data: string; ratio: number }> {
  // スマートフォンの写真の向きも、ここで直る
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(bitmap.width * scale));
  canvas.height = Math.max(1, Math.round(bitmap.height * scale));
  const context = canvas.getContext("2d");
  if (!context) throw new Error("画像を描けません");
  // JPEG は透けないので、透けている所は白にする
  context.fillStyle = "white";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close();
  const [, data] = canvas.toDataURL("image/jpeg", 0.8).split(",");
  return { data, ratio: canvas.height / canvas.width };
}
