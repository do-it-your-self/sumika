import { useLayoutEffect, useRef } from "react";
import "./sumika-animation.css";

/**
 * SUMIKA の文字と屋根が組み上がる動きを繰り返す。地は塗らず、線は置いた所の文字の色になる。
 * 飾りなので読み上げない。何を待っているかは、呼ぶ側が文で伝える。
 */
export function SumikaAnimation() {
  const svgRef = useRef<SVGSVGElement>(null);

  // 読み込みの表示は、段階が進むと作り直される。ページを開いた時を始まりにして、続きから流す
  useLayoutEffect(() => {
    // テストの環境（jsdom）には、getAnimations が無い
    const animations = svgRef.current?.getAnimations?.({ subtree: true }) ?? [];
    for (const animation of animations) animation.startTime = 0;
  }, []);

  return (
    // 枠の左右の端は、下の線の両端。動き始めの文字は枠の外に出るので、切り取らない
    <svg
      ref={svgRef}
      className="sumika-animation w-60 overflow-visible"
      viewBox="32.5 8 285 152"
      aria-hidden="true"
    >
      <g transform="translate(40 0)">
        <path
          className="sumika-letter sumika-s"
          d="M26.5 91.5 C25 85.5 20.5 82 14 82 C7 82 1.5 86.5 1.5 93.5 C1.5 101 8 103.5 14 105.5 C20.5 107.5 26.5 110.5 26.5 118 C26.5 125.5 21 130 14 130 C7.5 130 2.5 126.5 1 120.5"
        />
      </g>
      <g transform="translate(88 0)">
        <path
          className="sumika-letter sumika-u"
          d="M0 82 V114 C0 124 7 130 16 130 C25 130 32 124 32 114 V82"
        />
      </g>
      <g transform="translate(142 0)">
        <path
          className="sumika-letter sumika-m"
          d="M0 130 V82 L20 111 L40 82 V130"
        />
      </g>
      <g transform="translate(204 0)">
        <path className="sumika-letter sumika-i" d="M0 82 V130" />
      </g>
      <g transform="translate(226 0)">
        <path
          className="sumika-letter sumika-k"
          d="M0 82 V130 M28 82 L1 110 M10.5 100.5 L30 130"
        />
      </g>
      <g transform="translate(272 0)">
        <path
          className="sumika-letter sumika-a"
          d="M0 130 L19 82 L38 130 M7.5 113.5 H30.5"
        />
      </g>
      <g transform="translate(220 62)">
        <path className="sumika-roof" d="M0 0 L48 -31 L96 0" />
      </g>
      <path className="sumika-underline" pathLength={1} d="M37 152 H313" />
    </svg>
  );
}
