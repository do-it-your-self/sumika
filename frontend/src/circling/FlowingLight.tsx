import { useEffect, useRef, useState } from "react";
import { Handwriting } from "../handwriting/Handwriting";
import type { Stroke } from "../handwriting/strokes";
import type { SplatScene } from "../house-viewer/splat-scene";
import type { LightPicture } from "./light-picture";

interface FlowingLightProps {
  scene: SplatScene;
  /** 書き終えた囲み */
  circles: Stroke[];
  /** 書いている途中の線 */
  writing?: Stroke[];
}

const NOTHING: Stroke[] = [];

/** 囲んだ線を、流れる光で、家の表示いっぱいに重ねる。動きを減らす設定では、流れを止める。 */
export function FlowingLight({
  scene,
  circles,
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
        opened = new LightPicture(container, scene.canvas);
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
    if (!picture) return;
    picture.show(circles, writing);
    const isStill = matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (isStill || circles.length + writing.length === 0) {
      // 画面の大きさが変わると、家も描き直される
      return scene.onDraw(() => picture.draw(0));
    }
    let frame = 0;
    const flow = (now: number) => {
      picture.draw(now / 1000);
      frame = requestAnimationFrame(flow);
    };
    frame = requestAnimationFrame(flow);
    return () => cancelAnimationFrame(frame);
  }, [picture, scene, circles, writing]);

  return (
    <div
      ref={containerRef}
      className="pointer-events-none absolute inset-0 overflow-hidden"
    >
      {isFailed && (
        <svg
          aria-hidden="true"
          viewBox="-0.5 -0.5 1 1"
          className="absolute left-1/2 h-full -translate-x-1/2 overflow-visible"
        >
          <Handwriting strokes={[...circles, ...writing]} />
        </svg>
      )}
    </div>
  );
}
