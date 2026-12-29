import type { CircledPlace } from "../api";
import { namePlace } from "./place-name";

/** 質問に付けた、囲んだ所の札。 */
export function CircledPlaces({ places }: { places: CircledPlace[] }) {
  return (
    <ul aria-label="囲んだ所" className="flex flex-wrap gap-1.5">
      {places.map((place, index) => (
        <li
          // biome-ignore lint/suspicious/noArrayIndexKey: 札は、中に状態を持たない
          key={index}
          className="rounded-md bg-field px-2 py-1 text-xs"
        >
          {namePlace(place)}
        </li>
      ))}
    </ul>
  );
}
