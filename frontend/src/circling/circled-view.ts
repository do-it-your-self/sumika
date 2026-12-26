import type { CircledPlace, CircledScreen } from "../api";
import { drawStrokes } from "../handwriting/strokes";
import type { SplatScene } from "../house-viewer/splat-scene";
import type { Viewpoint } from "../house-viewer/viewpoint";

/** ペンで囲んだ画面。 */
export interface CircledView {
  viewpoint: Viewpoint;
  /** 囲んだ線を描く前の画面 */
  picture: HTMLCanvasElement;
  places: CircledPlace[];
}

/** 囲んだ所を足す。前と違う視点で囲んだら、前の囲みは残さない。 */
export function addPlace(
  view: CircledView | null,
  scene: SplatScene,
  place: CircledPlace,
): CircledView {
  if (view?.viewpoint === scene.viewpoint) {
    return { ...view, places: [...view.places, place] };
  }
  return {
    viewpoint: scene.viewpoint,
    // 小さな物も見分けられるように、画面と同じ細かさで残す
    picture: scene.capture(scene.canvas.height),
    places: [place],
  };
}

/** 囲んだ所を外す。1 つも残らなければ null。 */
export function removePlace(
  view: CircledView,
  place: CircledPlace,
): CircledView | null {
  const places = view.places.filter((one) => one !== place);
  if (places.length === 0) return null;
  return { ...view, places };
}

/** 囲んだ画面のうちの 1 か所を、引用に足す。1 つの質問に送れる画面は 1 枚なので、違う視点の引用は残さない。 */
export function quotePlace(
  quoted: CircledView | null,
  view: CircledView,
  place: CircledPlace,
): CircledView {
  if (quoted?.viewpoint !== view.viewpoint) {
    return { ...view, places: [place] };
  }
  if (quoted.places.includes(place)) return quoted;
  return { ...quoted, places: [...quoted.places, place] };
}

/** 質問と一緒に送る形にする。 */
export function screenOf({ picture, places }: CircledView): CircledScreen {
  const drawn = document.createElement("canvas");
  drawn.width = picture.width;
  drawn.height = picture.height;
  drawn.getContext("2d")?.drawImage(picture, 0, 0);
  drawStrokes(
    drawn,
    places.map(({ line }) => line),
  );
  const [, base64] = drawn.toDataURL("image/jpeg", 0.9).split(",");
  return {
    circles: places.map(({ line, object }) => ({
      line,
      object_id: object?.object_id ?? null,
    })),
    picture: base64,
  };
}
