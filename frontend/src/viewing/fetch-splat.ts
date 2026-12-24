import { getPropertySplat } from "../api";

/** 物件で最初に見せる家の Splat を、ログイン中の人として受け取り始める。 */
export async function fetchSplat(
  propertyId: number,
  signal: AbortSignal,
): Promise<Response> {
  const { response } = await getPropertySplat({
    path: { property_id: propertyId },
    signal,
    // 大きいので、中身は、届いた分から呼び出し側が読む
    parseAs: "stream",
    throwOnError: true,
  });
  return response;
}
