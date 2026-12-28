import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { CircledPlace } from "../api";
import { listScanObjectsOptions } from "../api/@tanstack/react-query.gen";
import { boundsOf, type Stroke } from "../handwriting/strokes";
import { WritingSurface } from "../handwriting/WritingSurface";
import type { SplatScene } from "../house-viewer/splat-scene";
import { FlowingLight } from "./FlowingLight";
import { findCircledObject } from "./find-circled-object";
import { PlaceActions } from "./PlaceActions";
import type { Circling } from "./use-circling";

/** これより小さい線は、触れただけとみなす。画面の高さが 1 */
const MIN_SIZE = 0.01;

interface CirclingLayerProps {
  scanKey: string;
  scene: SplatScene;
  circling: Circling;
  /** place は、メモにする囲み。囲まずに書き始めるときは無い */
  onWriteMemo: (place?: CircledPlace) => void;
}

/** 止めた画面に重ね、物をペンで囲む所。囲んだ所を押すと、質問かメモかを選べる。 */
export function CirclingLayer({
  scanKey,
  scene,
  circling,
  onWriteMemo,
}: CirclingLayerProps) {
  const { data: objects = [] } = useQuery(
    listScanObjectsOptions({ path: { key: scanKey } }),
  );
  const [drawing, setDrawing] = useState<Stroke[]>([]);
  const [chosen, setChosen] = useState<CircledPlace | null>(null);
  let places: CircledPlace[] = [];
  // 前に違う視点で囲んだ線は、今の画面とずれる
  if (circling.view?.viewpoint === scene.viewpoint) {
    places = circling.view.places;
  }

  async function addCircle(line: Stroke) {
    const { width, height } = boundsOf([line]);
    if (Math.max(width, height) < MIN_SIZE) {
      stopDrawing(line);
      return;
    }
    const { viewpoint } = scene;
    const found = await findCircledObject(scene, scanKey, line, objects);
    stopDrawing(line);
    // 待つ間に歩いていたら、線は今の画面とずれている
    if (scene.viewpoint !== viewpoint) return;
    let object: CircledPlace["object"] = null;
    if (found) object = { object_id: found.id, name: found.label.ja };
    circling.add(scene, { line, object });
  }

  /** 囲みになった線や、触れただけの線を、書いている線から外す。 */
  function stopDrawing(line: Stroke) {
    setDrawing((lines) => lines.filter((one) => one !== line));
  }

  let hint: string | undefined;
  if (places.length === 0) {
    hint = "質問したい物や、メモを残したい物を、ペンで囲んでください";
  } else if (!chosen && !circling.quoted) {
    hint = "囲んだ所を押すか、チャットへ運んでください";
  }

  return (
    <>
      <WritingSurface
        label="物を囲む所"
        strokes={[...places.map(({ line }) => line), ...drawing]}
        hidesStrokes
        onChange={(strokes) => {
          setChosen(null);
          setDrawing(strokes.slice(places.length));
        }}
        onStrokeEnd={addCircle}
      />
      <FlowingLight scene={scene} places={places} writing={drawing} />
      <PlaceActions
        places={places}
        chosen={chosen}
        onChoose={setChosen}
        onAsk={(place) => {
          setChosen(null);
          circling.quote(place);
        }}
        onWriteMemo={onWriteMemo}
        onRemove={circling.remove}
      />
      <div className="absolute top-28 left-4 flex max-w-[calc(100%-2rem)] flex-wrap items-center gap-2 text-sm">
        <div className="flex rounded-full bg-panel p-1 shadow-md">
          <button
            type="button"
            onClick={circling.finish}
            className="rounded-full bg-accent px-4 py-1.5 font-bold text-background"
          >
            囲み終える
          </button>
          <button
            type="button"
            onClick={() => onWriteMemo()}
            className="rounded-full px-3 hover:bg-foreground/10"
          >
            囲まずにメモを書く
          </button>
        </div>
        {hint && (
          <p className="rounded-lg bg-panel shadow-md px-4 py-2">{hint}</p>
        )}
      </div>
    </>
  );
}
