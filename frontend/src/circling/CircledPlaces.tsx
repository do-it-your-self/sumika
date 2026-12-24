import { X } from "lucide-react";
import type { CircledPlace } from "../api";
import { namePlace } from "./place-name";

interface CircledPlacesProps {
  places: CircledPlace[];
  /** 渡すと、1 つずつ外せる */
  onRemove?: (place: CircledPlace) => void;
}

/** 質問に付けた、囲んだ所の札。 */
export function CircledPlaces({ places, onRemove }: CircledPlacesProps) {
  return (
    <ul aria-label="囲んだ所" className="flex flex-wrap gap-1.5">
      {places.map((place, index) => (
        <li
          // biome-ignore lint/suspicious/noArrayIndexKey: 札は、中に状態を持たない
          key={index}
          className="flex items-center gap-1 rounded-md bg-field px-2 py-1 text-xs"
        >
          {namePlace(place)}
          {onRemove && (
            <button
              type="button"
              aria-label={`${namePlace(place)}を外す`}
              onClick={() => onRemove(place)}
              className="-my-1 -mr-2 p-2"
            >
              <X aria-hidden="true" className="size-4" />
            </button>
          )}
        </li>
      ))}
    </ul>
  );
}
