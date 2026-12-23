import { type PointerEvent, useState } from "react";
import { STANDING_STILL, type WalkInput } from "./viewpoint";

/** つまみが動く半径（px）。土台（size-28）とつまみ（size-12）の差の半分 */
const REACH = 32;

interface WalkStickProps {
  onTilt: (input: WalkInput) => void;
}

/** 指やペンで歩くためのスティック。倒した方へ、倒した分の速さで歩く。 */
export function WalkStick({ onTilt }: WalkStickProps) {
  const [knob, setKnob] = useState({ x: 0, y: 0 });

  function tilt(event: PointerEvent<HTMLElement>) {
    const base = event.currentTarget.getBoundingClientRect();
    const x = event.clientX - (base.left + base.width / 2);
    const y = event.clientY - (base.top + base.height / 2);
    // 土台の外まで動かしても、つまみは縁で止める
    const scale = Math.min(1, REACH / Math.hypot(x, y));
    setKnob({ x: x * scale, y: y * scale });
    onTilt({
      forward: (-y * scale) / REACH,
      right: (x * scale) / REACH,
      turn: 0,
    });
  }

  function release() {
    setKnob({ x: 0, y: 0 });
    onTilt(STANDING_STILL);
  }

  return (
    <div
      aria-hidden="true"
      className="pointer-events-auto hidden size-28 touch-none place-content-center rounded-full bg-panel/70 any-pointer-coarse:grid"
      onPointerDown={(event) => {
        event.currentTarget.setPointerCapture(event.pointerId);
        tilt(event);
      }}
      onPointerMove={(event) => {
        if (event.currentTarget.hasPointerCapture(event.pointerId)) tilt(event);
      }}
      onLostPointerCapture={release}
    >
      <div
        className="size-12 rounded-full bg-accent"
        style={{ transform: `translate(${knob.x}px, ${knob.y}px)` }}
      />
    </div>
  );
}
