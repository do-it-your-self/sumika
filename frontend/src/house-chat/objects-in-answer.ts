import type { HouseObject } from "../api";
import type { Basis } from "./conversation";

/** 段落の根拠になった物を、出てきた順に、1 回ずつ返す。 */
export function objectsOf(bases: Basis[]): HouseObject[] {
  const objects = new Map<number, HouseObject>();
  for (const basis of bases) {
    if (basis.type !== "fact" && basis.type !== "room") continue;
    for (const object of basis.objects) objects.set(object.object_id, object);
  }
  return [...objects.values()];
}
