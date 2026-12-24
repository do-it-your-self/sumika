import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { CircledPlace } from "../api";
import { listScanObjectsOptions } from "../api/@tanstack/react-query.gen";
import { boundsOf, type Stroke } from "../handwriting/strokes";
import { WritingSurface } from "../handwriting/WritingSurface";
import type { SplatScene } from "../house-viewer/splat-scene";
import { findCircledObject } from "./find-circled-object";
import { namePlace } from "./place-name";
import type { Circling } from "./use-circling";

/** これより小さい線は、触れただけとみなす。画面の高さが 1 */
const MIN_SIZE = 0.01;

interface CirclingLayerProps {
  scanKey: string;
  scene: SplatScene;
  circling: Circling;
}

/** 止めた画面に重ね、聞きたい物をペンで囲む所。囲んだ所には、物の名前の札を出す。 */
export function CirclingLayer({
  scanKey,
  scene,
  circling,
}: CirclingLayerProps) {
  const { data: objects = [] } = useQuery(
    listScanObjectsOptions({ path: { key: scanKey } }),
  );
  const [drawing, setDrawing] = useState<Stroke[]>([]);
  let places: CircledPlace[] = [];
  // 前に違う視点で囲んだ線は、今の画面とずれる
  if (circling.view?.viewpoint === scene.viewpoint) {
    places = circling.view.places;
  }

  function addCircle(line: Stroke) {
    setDrawing([]);
    const { width, height } = boundsOf([line]);
    if (Math.max(width, height) < MIN_SIZE) return;
    const found = findCircledObject(scene, line, objects);
    let object: CircledPlace["object"] = null;
    if (found) object = { object_id: found.id, name: found.label.ja };
    circling.add(scene, { line, object });
  }

  return (
    <>
      <WritingSurface
        label="聞きたい物を囲む所"
        strokes={[...places.map(({ line }) => line), ...drawing]}
        onChange={(strokes) => setDrawing(strokes.slice(places.length))}
        onStrokeEnd={addCircle}
      />
      <PlaceTags places={places} />
      <div className="absolute top-28 left-4 flex max-w-[calc(100%-2rem)] flex-wrap items-center gap-2 text-sm">
        <button
          type="button"
          onClick={circling.finish}
          className="rounded-full bg-accent px-4 py-2.5 font-bold text-background"
        >
          囲み終える
        </button>
        {places.length === 0 && (
          <p className="rounded-lg bg-panel px-4 py-2">
            聞きたい物を、ペンで囲んでください
          </p>
        )}
      </div>
    </>
  );
}

function PlaceTags({ places }: { places: CircledPlace[] }) {
  return (
    <ul className="@container-size pointer-events-none absolute inset-0 overflow-hidden text-sm">
      {places.map((place, index) => {
        const { left, top, width } = boundsOf([place.line]);
        return (
          <li
            // biome-ignore lint/suspicious/noArrayIndexKey: 札は、中に状態を持たない
            key={index}
            className="absolute -translate-x-1/2 -translate-y-full whitespace-nowrap rounded-md bg-panel px-2 py-1"
            style={{
              left: `calc(50% + ${(left + width / 2) * 100}cqh)`,
              // 線に重ねず、画面の上にもはみ出さない
              top: `max(2rem, calc(50% + ${top * 100}cqh - 0.5rem))`,
            }}
          >
            {namePlace(place)}
          </li>
        );
      })}
    </ul>
  );
}
