import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { listServers } from "./launcher";

/** 動いているものの一覧と、起動や停止 */
export function useServers() {
  const queryClient = useQueryClient();
  const { data: servers = [], error } = useQuery({
    queryKey: ["servers"],
    queryFn: listServers,
    // 起動の進み具合や、ランチャーの外での起動と停止にも追いつく
    refetchInterval: 2000,
  });
  const operation = useMutation({
    mutationFn: (operate: () => Promise<void>) => operate(),
    // 一覧が新しくなるまで、次の操作を待たせる
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["servers"] }),
  });
  return {
    servers,
    operate: operation.mutate,
    isOperating: operation.isPending,
    error: operation.error ?? error,
  };
}
