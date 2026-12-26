import {
  queryOptions,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { readQuality, saveQuality } from "./saved-quality";

const qualityOptions = queryOptions({
  queryKey: ["viewingQuality"],
  queryFn: readQuality,
  // 通信の失敗は Amplify が試し直すので、重ねて待たせない
  retry: false,
});

/** ログイン中の人が選んだ、内見の品質。 */
export function useViewingQuality() {
  return useQuery(qualityOptions);
}

/** 内見の品質を選び、アカウントに保存する。 */
export function useChooseQuality() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: saveQuality,
    // 続けて選んだときは、1 つずつ順に送り、最後に選んだものを残す
    scope: { id: "viewingQuality" },
    // 保存する前の値を、あとから受け取って上書きしないようにする
    onMutate: () => queryClient.cancelQueries(qualityOptions),
    onSuccess: (_, quality) =>
      queryClient.setQueryData(qualityOptions.queryKey, quality),
  });
}
