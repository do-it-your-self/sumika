import { boundsOf, type Stroke } from "../handwriting/strokes";

/** 囲んだ線のすぐ上に、札を置く translate。線に重ねず、画面の外にもはみ出さない。minTop より上には置かない。 */
export function tagPosition(line: Stroke, minTop: string): string {
  const { left, top, width } = boundsOf([line]);
  const center = `50cqw + ${(left + width / 2) * 100}cqh`;
  // % は、札の大きさに対する割合
  return `clamp(0.5rem, ${center} - 50%, 100cqw - 100% - 0.5rem) max(${minTop}, 50cqh + ${top * 100}cqh - 100% - 0.5rem)`;
}
