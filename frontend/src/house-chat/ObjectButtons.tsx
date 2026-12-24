import { MapPin } from "lucide-react";
import type { HouseObject } from "../api";

interface ObjectButtonsProps {
  objects: HouseObject[];
  onVisit: (objectId: number) => void;
}

/** 答えに出てきた物。押すと、家の表示が、その物の見える所へ移る。 */
export function ObjectButtons({ objects, onVisit }: ObjectButtonsProps) {
  if (objects.length === 0) return null;
  return (
    <ul className="flex flex-wrap gap-1.5">
      {objects.map(({ object_id, name }) => (
        <li key={object_id}>
          <button
            type="button"
            aria-label={`${name} の場所へ移る`}
            onClick={() => onVisit(object_id)}
            className="flex items-center gap-1 rounded-lg bg-field px-2.5 py-1.5 text-accent"
          >
            <MapPin aria-hidden="true" className="size-4 shrink-0" />
            {name}
          </button>
        </li>
      ))}
    </ul>
  );
}
