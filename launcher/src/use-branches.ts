import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchBranches, listBranches } from "./launcher";

/** 選べるブランチ */
export function useBranches() {
  const queryClient = useQueryClient();
  const { data: branches = ["main"], error } = useQuery({
    queryKey: ["branches"],
    queryFn: listBranches,
  });
  const refresh = useMutation({
    mutationFn: fetchBranches,
    onSuccess: (latest) => queryClient.setQueryData(["branches"], latest),
  });
  return {
    branches,
    refresh: () => refresh.mutate(),
    isRefreshing: refresh.isPending,
    error: refresh.error ?? error,
  };
}
