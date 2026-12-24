import { useEffect } from "react";
import { useSearchParams } from "react-router";

const OBJECT = "object";

/** 物が見える所から内見を始めるリンク。 */
export function linkToObject(propertyId: number, objectId: number): string {
  return `/properties/${propertyId}/viewing?${OBJECT}=${objectId}`;
}

/** 開いたリンクが物を指していたら、その物を見に行く。 */
export function useObjectInLink(visit: (objectId: number) => void) {
  const objectId = useSearchParams()[0].get(OBJECT);
  useEffect(() => {
    if (objectId) visit(Number(objectId));
  }, [objectId, visit]);
}
