import { useEffect, useRef, useState } from "react";
import type { CircledPlace } from "../api";
import { Handwriting } from "../handwriting/Handwriting";
import type { Stroke } from "../handwriting/strokes";
import type { SplatScene } from "../house-viewer/splat-scene";
import type { LightPicture } from "./light-picture";
import { PlaceLight } from "./PlaceLight";

interface FlowingLightProps {
  scene: SplatScene;
  /** 囲み終えた所 */
  places?: CircledPlace[];
  /** 書いている途中の線 */
  writing?: Stroke[];
}

const NOTHING: Stroke[] = [];
const NOWHERE: CircledPlace[] = [];

/** 囲んだ所ごとの key。前の囲みを外しても、残りの光を最初からやり直さないようにする */
const placeKeys = new WeakMap<CircledPlace, string>();

function keyOf(place: CircledPlace): string {
  const key = placeKeys.get(place) ?? crypto.randomUUID();
  placeKeys.set(place, key);
  return key;
}

/** 囲んだ線、その内側、囲んだ物を、流れる光で、家の表示いっぱいに重ねる。動きを減らす設定では、流れを止める。 */
export function FlowingLight({
  scene,
  places = NOWHERE,
  writing = NOTHING,
}: FlowingLightProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [picture, setPicture] = useState<LightPicture>();
  const [isFailed, setIsFailed] = useState(false);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    let isLeft = false;
    let opened: LightPicture | undefined;
    const open = async () => {
      try {
        // 3D を描く部品は大きいので、家の表示と同じく、あとから読み込む
        const { LightPicture } = await import("./light-picture");
        if (isLeft) return;
        opened = new LightPicture(
          container,
          scene.canvas,
          matchMedia("(prefers-reduced-motion: reduce)").matches,
        );
        setPicture(opened);
      } catch (error) {
        console.error(error);
        if (!isLeft) setIsFailed(true);
      }
    };
    void open();
    return () => {
      isLeft = true;
      opened?.dispose();
    };
  }, [scene]);

  useEffect(() => {
    // 画面の大きさが変わると、家も描き直される
    if (picture) return scene.onDraw(() => picture.refresh());
  }, [picture, scene]);

  useEffect(() => {
    picture?.showLines(
      places.map(({ line }) => line),
      writing,
    );
  }, [picture, places, writing]);

  return (
    <div
      ref={containerRef}
      className="pointer-events-none absolute inset-0 overflow-hidden"
    >
      {picture &&
        places.map((place) => (
          <PlaceLight
            key={keyOf(place)}
            scene={scene}
            picture={picture}
            place={place}
          />
        ))}
      {isFailed && (
        <svg
          aria-hidden="true"
          viewBox="-0.5 -0.5 1 1"
          className="absolute left-1/2 h-full -translate-x-1/2 overflow-visible"
        >
          <Handwriting
            strokes={[...places.map(({ line }) => line), ...writing]}
          />
        </svg>
      )}
    </div>
  );
}
