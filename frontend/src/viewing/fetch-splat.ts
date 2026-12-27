import { getPropertySplat, getPropertySplatLocation } from "../api";

/** 物件で最初に見せる家の Splat を、ログイン中の人として受け取り始める。 */
export async function fetchSplat(
  propertyId: number,
  signal: AbortSignal,
): Promise<Response> {
  const request = {
    path: { property_id: propertyId },
    signal,
    throwOnError: true,
  } as const;
  // URL は短い間しか使えないので、残しておかず、読むたびに聞く
  const { data: location } = await getPropertySplatLocation(request);
  if (location.url) return fetch(location.url, { signal });

  const { response } = await getPropertySplat({
    ...request,
    // 大きいので、中身は、届いた分から呼び出し側が読む
    parseAs: "stream",
  });
  return response;
}
