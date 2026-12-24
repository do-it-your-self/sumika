import type { HouseObject } from "../api";
import { linkToObject } from "../object-visit/object-in-link";
import { SceneLink } from "./SceneLink";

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
          <SceneLink to={linkToObject(propertyId, object_id)}>
            {name} を 3D で見る
          </SceneLink>
        </li>
      ))}
    </ul>
  );
}
