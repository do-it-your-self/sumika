import { useLayoutEffect, useRef } from "react";
import { SumikaShapes } from "../sumika-logo/SumikaShapes";
import "./sumika-animation.css";

// 読み込みの表示は、段階が進むと作り直される。続きから流すため、最初に出た時刻を引き継ぐ
let shownCount = 0;
let startedAt: number | undefined;

/**
 * SUMIKA の文字と屋根が組み上がる動きを繰り返す。地は塗らず、線は置いた所の文字の色になる。
 * 飾りなので読み上げない。何を待っているかは、呼ぶ側が文で伝える。
 */
export function SumikaAnimation() {
  const svgRef = useRef<SVGSVGElement>(null);

  useLayoutEffect(() => {
    shownCount += 1;
    startedAt ??= performance.now();
    // テストの環境（jsdom）には、getAnimations が無い
    const animations = svgRef.current?.getAnimations?.({ subtree: true }) ?? [];
    for (const animation of animations) animation.startTime = startedAt;
    return () => {
      shownCount -= 1;
      // 作り直しでは、次の表示がすぐに出る。出なければ読み込みは終わりなので、時刻を忘れる
      queueMicrotask(() => {
        if (shownCount === 0) startedAt = undefined;
      });
    };
  }, []);

  return (
    // 枠の左右の端は、下の線の両端。動き始めの文字は枠の外に出るので、切り取らない
    <svg
      ref={svgRef}
      className="sumika-animation w-60 overflow-visible"
      viewBox="32.5 8 285 152"
      aria-hidden="true"
    >
      <SumikaShapes />
    </svg>
  );
}
