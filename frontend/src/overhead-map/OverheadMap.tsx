import {
  type PointerEvent,
  type ReactNode,
  type SVGProps,
  useEffect,
  useRef,
} from "react";
import type { FloorPicture } from "./draw-floors";

/** 図の上の位置。家の座標の x と z で、長さはメートル。 */
export type MapPoint = [x: number, z: number];

interface OverheadMapProps extends SVGProps<SVGSVGElement> {
  picture: FloorPicture;
  /** 図に重ねるもの。SVG の要素を、家の座標の x と z で置く */
  children?: ReactNode;
}

/** 上から見た家の図。縦横の比を保って、枠いっぱいに出す。 */
export function OverheadMap({
  picture,
  children,
  ...svgProps
}: OverheadMapProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const { area, columns, rows, pixels } = picture;

  useEffect(() => {
    canvasRef.current
      ?.getContext("2d")
      ?.putImageData(new ImageData(pixels, columns, rows), 0, 0);
  }, [pixels, columns, rows]);

  return (
    <div className="relative size-full">
      <canvas
        ref={canvasRef}
        width={columns}
        height={rows}
        className="absolute size-full object-contain"
      />
      {/* biome-ignore lint/a11y/noSvgWithoutTitle: 名前は、使う側が aria-label で付ける */}
      <svg
        viewBox={`${area.left} ${area.top} ${area.width} ${area.height}`}
        className="absolute size-full touch-none"
        {...svgProps}
      >
        {children}
      </svg>
    </div>
  );
}

/** 指やマウスの位置を、図の上の位置に直す。 */
export function locateOnMap({
  currentTarget,
  clientX,
  clientY,
}: PointerEvent<SVGSVGElement>): MapPoint {
  const toMap = currentTarget.getScreenCTM()?.inverse();
  const { x, y } = new DOMPoint(clientX, clientY).matrixTransform(toMap);
  return [x, y];
}
