import { useMutation } from "@tanstack/react-query";
import { useCallback, useState } from "react";
import { getObject, listObjectSplats } from "../api";
import type { Destination } from "../house-viewer/destination";
import type { Viewpoint } from "../house-viewer/viewpoint";
import { viewpointOfObject } from "./viewpoint-of-object";

export interface ObjectVisit {
  /** 選んだ所。同じ所をもう一度選んでも、新しいものになる */
  destination?: Destination;
  /** 選んだ物の場所が分からなかった */
  isFailed: boolean;
  visit: (objectId: number) => void;
  /** 物ではなく、決まった視点へ行く */
  goTo: (viewpoint: Viewpoint) => void;
}

/** 選んだ物か場所を見に行く。続けて選んだときは、最後に選んだ所へ行く。 */
export function useObjectVisit(): ObjectVisit {
  const [destination, setDestination] = useState<Destination>();
  const { isError, mutate, reset } = useMutation({
    mutationFn: findDestination,
  });
  const visit = useCallback(
    // 続けて選ぶと、最後の 1 つだけが知らされる
    (objectId: number) => mutate(objectId, { onSuccess: setDestination }),
    [mutate],
  );
  const goTo = useCallback(
    (viewpoint: Viewpoint) => {
      // 前に選んだ物の場所が、あとから分かっても、そちらへ行かない
      reset();
      setDestination({ viewpoint, splats: [] });
    },
    [reset],
  );
  return { destination, isFailed: isError, visit, goTo };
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
