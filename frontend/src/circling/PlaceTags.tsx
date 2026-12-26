import { X } from "lucide-react";
import type { CircledPlace } from "../api";
import { boundsOf } from "../handwriting/strokes";
import { namePlace } from "./place-name";

interface PlaceTagsProps {
  places: CircledPlace[];
  /** 渡すと、札の ✕ で囲みを消せる */
  onRemove?: (place: CircledPlace) => void;
}

/** 囲んだ所のそばに出す、名前の札。 */
export function PlaceTags({ places, onRemove }: PlaceTagsProps) {
  return (
    <ul className="@container-size pointer-events-none absolute inset-0 overflow-hidden text-sm">
      {places.map((place, index) => {
        const { left, top, width } = boundsOf([place.line]);
        const center = `50cqw + ${(left + width / 2) * 100}cqh`;
        return (
          <li
            // biome-ignore lint/suspicious/noArrayIndexKey: 札は、中に状態を持たない
            key={index}
            className="absolute flex min-h-8 items-center whitespace-nowrap rounded-md bg-panel px-2 shadow-md"
            style={{
              // 線に重ねず、画面の外にもはみ出さない。% は、札の大きさに対する割合
              translate: `clamp(0.5rem, ${center} - 50%, 100cqw - 100% - 0.5rem) max(0.5rem, 50cqh + ${top * 100}cqh - 100% - 0.5rem)`,
            }}
          >
            {namePlace(place)}
            {onRemove && (
              <button
                type="button"
                aria-label={`${namePlace(place)}の囲みを消す`}
                onClick={() => onRemove(place)}
                className="pointer-events-auto -mr-2 grid size-8 place-items-center rounded-md hover:bg-foreground/10 pointer-coarse:size-11"
              >
                <X aria-hidden="true" className="size-4" />
              </button>
            )}
          </li>
        );
      })}
    </ul>
  );
}
