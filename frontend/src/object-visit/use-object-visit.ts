import { useMutation } from "@tanstack/react-query";
import { getObject, listObjectSplats } from "../api";
import type { Destination } from "../house-viewer/destination";
import { viewpointOfObject } from "./viewpoint-of-object";

export interface ObjectVisit {
  /** 物が見える所。同じ物をもう一度選んでも、新しいものになる */
  destination?: Destination;
  isFailed: boolean;
  visit: (objectId: number) => void;
}

/** 選んだ物を見に行く。続けて選んだときは、最後に選んだ物へ行く。 */
export function useObjectVisit(): ObjectVisit {
  const { data, isError, mutate } = useMutation({
    mutationFn: findDestination,
  });
  return { destination: data, isFailed: isError, visit: mutate };
}

async function findDestination(objectId: number): Promise<Destination> {
  const request = {
    path: { object_id: objectId },
    throwOnError: true,
  } as const;
  const [object, splats] = await Promise.all([
    getObject(request),
    listObjectSplats(request),
  ]);
  const viewpoint = viewpointOfObject(object.data);
  if (!viewpoint) throw new Error(`物 ${objectId} の写真がありません`);
  return { viewpoint, splats: splats.data };
}
