import { useMutation } from "@tanstack/react-query";
import { getObject } from "../api";
import type { Viewpoint } from "../house-viewer/viewpoint";
import { viewpointOfObject } from "./viewpoint-of-object";

export interface ObjectVisit {
  /** 物を見る視点。同じ物をもう一度選んでも、新しいものになる */
  destination?: Viewpoint;
  isFailed: boolean;
  visit: (objectId: number) => void;
}

/** 選んだ物を見に行く。続けて選んだときは、最後に選んだ物へ行く。 */
export function useObjectVisit(): ObjectVisit {
  const { data, isError, mutate } = useMutation({
    mutationFn: findViewpoint,
  });
  return { destination: data, isFailed: isError, visit: mutate };
}

async function findViewpoint(objectId: number): Promise<Viewpoint> {
  const { data } = await getObject({
    path: { object_id: objectId },
    throwOnError: true,
  });
  const viewpoint = viewpointOfObject(data);
  if (!viewpoint) throw new Error(`物 ${objectId} の写真がありません`);
  return viewpoint;
}
