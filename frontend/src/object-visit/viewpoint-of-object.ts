import type { ObjectDetail } from "../api";
import { lookAt, type Viewpoint } from "../house-viewer/viewpoint";

/**
 * 物が一番よく写っている写真を撮った所から、物を真ん中に見る視点。
 * 撮った所からなら、3DGS が崩れずに見える。写真が無い物には、見る所が無い。
 */
export function viewpointOfObject(object: ObjectDetail): Viewpoint | null {
  if (!object.thumbnail) return null;
  const [x, y, z] = object.thumbnail.viewer_camera.position;
  const [minX, minY, minZ] = object.box_min;
  const [maxX, maxY, maxZ] = object.box_max;
  const center = {
    x: (minX + maxX) / 2,
    y: (minY + maxY) / 2,
    z: (minZ + maxZ) / 2,
  };
  return lookAt({ x, y, z }, center);
}
