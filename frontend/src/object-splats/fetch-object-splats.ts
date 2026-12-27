import { getObjectSplatNumbersLocation, listObjectSplats } from "../api";

/** 物を作っている粒の番号（家のファイルの中での並び順）を、小さい順に返す。 */
export async function fetchObjectSplats(objectId: number): Promise<number[]> {
  const request = {
    path: { object_id: objectId },
    throwOnError: true,
  } as const;
  // URL は短い間しか使えないので、残しておかず、読むたびに聞く
  const { data: location } = await getObjectSplatNumbersLocation(request);
  if (!location.url) return (await listObjectSplats(request)).data;

  const response = await fetch(location.url);
  if (!response.ok) {
    throw new Error(
      `粒の番号のファイルを読めませんでした（HTTP ${response.status}）`,
    );
  }
  return findSplats(await response.arrayBuffer(), location.object_number);
}

/** ファイルには、粒ごとに、物の番号が 2 バイト（リトルエンディアン）で並ぶ。 */
function findSplats(file: ArrayBuffer, objectNumber: number): number[] {
  const splats: number[] = [];
  new Uint16Array(file).forEach((number, splat) => {
    if (number === objectNumber) splats.push(splat);
  });
  return splats;
}
