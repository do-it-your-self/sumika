import type { Viewpoint } from "../house-viewer/viewpoint";

const VIEWPOINT = "viewpoint";

/** 決まった視点から内見を始めるリンク。 */
export function linkToViewpoint(
  propertyId: number,
  { x, y, z, yaw, pitch }: Viewpoint,
): string {
  const numbers = [x, y, z, yaw, pitch].join(",");
  return `/properties/${propertyId}/viewing?${VIEWPOINT}=${numbers}`;
}

/** 開いたリンクが指す視点。指していないか、読めなければ null。 */
export function viewpointInLink(query: URLSearchParams): Viewpoint | null {
  const numbers = query.get(VIEWPOINT)?.split(",").map(Number);
  if (numbers?.length !== 5 || !numbers.every(Number.isFinite)) return null;
  const [x, y, z, yaw, pitch] = numbers;
  return { x, y, z, yaw, pitch };
}
