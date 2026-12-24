import { MapPin } from "lucide-react";
import { Link } from "react-router";
import type { HouseObject } from "../api";
import { linkToObject } from "../object-visit/object-in-link";

interface ObjectLinksProps {
  propertyId: number;
  objects: HouseObject[];
}

/** 答えに出てきた物。押すと、その物が見える所から内見を始める。 */
export function ObjectLinks({ propertyId, objects }: ObjectLinksProps) {
  if (objects.length === 0) return null;
  return (
    <ul className="flex flex-wrap gap-1.5">
      {objects.map(({ object_id, name }) => (
        <li key={object_id}>
          <Link
            to={linkToObject(propertyId, object_id)}
            className="flex items-center gap-1 rounded-lg bg-field px-2.5 py-1.5 text-accent"
          >
            <MapPin aria-hidden="true" className="size-4 shrink-0" />
            {name} を 3D で見る
          </Link>
        </li>
      ))}
    </ul>
  );
}
