import type { CircledPlace } from "../api";
import { boundsOf } from "../handwriting/strokes";
import { namePlace } from "./place-name";

/** 囲んだ所のそばに出す、名前の札。 */
export function PlaceTags({ places }: { places: CircledPlace[] }) {
  return (
    <ul className="@container-size pointer-events-none absolute inset-0 overflow-hidden text-sm">
      {places.map((place, index) => {
        const { left, top, width } = boundsOf([place.line]);
        return (
          <li
            // biome-ignore lint/suspicious/noArrayIndexKey: 札は、中に状態を持たない
            key={index}
            className="absolute -translate-x-1/2 -translate-y-full whitespace-nowrap rounded-md bg-panel shadow-md px-2 py-1"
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
