import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import type { CircledPlace } from "../api";
import { listScanObjectsOptions } from "../api/@tanstack/react-query.gen";
import { boundsOf, type Stroke } from "../handwriting/strokes";
import { WritingSurface } from "../handwriting/WritingSurface";
import type { SplatScene } from "../house-viewer/splat-scene";
import { FlowingLight } from "./FlowingLight";
import { findCircledObject } from "./find-circled-object";

/** これより小さい線は、触れただけとみなす。画面の高さが 1 */
const MIN_SIZE = 0.01;

interface CirclingLayerProps {
  scanKey: string;
  scene: SplatScene;
  /** place は、メモにする囲み */
  onWriteMemo: (place: CircledPlace) => void;
}

/** 止めた画面に重ね、物をペンで囲む所。囲むと、すぐに、その所のメモを開く。 */
export function CirclingLayer({
  scanKey,
  scene,
  onWriteMemo,
}: CirclingLayerProps) {
  const { data: objects = [] } = useQuery(
    listScanObjectsOptions({ path: { key: scanKey } }),
  );
  const [drawing, setDrawing] = useState<Stroke[]>([]);
  // 囲んだ物を調べている間は true。その間に引いた線では、メモを開かない
  const isFindingRef = useRef(false);
  // 調べている間にペンをやめたら、メモを開かない
  const isShownRef = useRef(false);
  useEffect(() => {
    isShownRef.current = true;
    return () => {
      isShownRef.current = false;
    };
  }, []);

  async function circle(line: Stroke) {
    const { width, height } = boundsOf([line]);
    if (Math.max(width, height) < MIN_SIZE || isFindingRef.current) {
      stopDrawing(line);
      return;
    }
    isFindingRef.current = true;
    const { viewpoint } = scene;
    const found = await findCircledObject(scene, scanKey, line, objects);
    if (!isShownRef.current) return;
    // 待つ間に歩いていたら、線は今の画面とずれている
    if (scene.viewpoint !== viewpoint) {
      isFindingRef.current = false;
      stopDrawing(line);
      return;
    }
    let object: CircledPlace["object"] = null;
    if (found) object = { object_id: found.id, name: found.label.ja };
    onWriteMemo({ line, object });
  }

  /** メモにしない線を、書いている線から外す。 */
  function stopDrawing(line: Stroke) {
    setDrawing((lines) => lines.filter((one) => one !== line));
  }

  return (
    <>
      <WritingSurface
        label="物を囲む所"
        strokes={drawing}
        hidesStrokes
        onChange={setDrawing}
        onStrokeEnd={circle}
      />
      <FlowingLight scene={scene} writing={drawing} />
      {/* ツールバーの上に出す。下の所にも線を引けるように、操作は通す */}
      <p className="pointer-events-none absolute inset-x-0 bottom-24 mx-auto w-max rounded-full bg-panel px-4 text-sm leading-10 shadow-md motion-safe:animate-emerge">
        メモを残したい場所をペンで囲んでください
      </p>
    </>
  );
}
