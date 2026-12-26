import type { CircledPlace } from "../api";
import { namePlace } from "./place-name";
import { tagPosition } from "./tag-position";

/** 囲んだ所のそばに出す、名前の札。 */
export function PlaceTags({ places }: { places: CircledPlace[] }) {
  return (
    <ul className="@container-size pointer-events-none absolute inset-0 overflow-hidden text-sm">
      {places.map((place, index) => (
        <li
          // biome-ignore lint/suspicious/noArrayIndexKey: 札は、中に状態を持たない
          key={index}
          className="absolute whitespace-nowrap rounded-md bg-panel px-2 leading-8 shadow-md"
          style={{ translate: tagPosition(place.line, "0.5rem") }}
        >
          {namePlace(place)}
        </li>
      ))}
    </ul>
  );
}
