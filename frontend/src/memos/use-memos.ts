import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { MemoDetail } from "../api";
import {
  createMemoMutation,
  deleteMemoMutation,
  listMemosOptions,
  listMemosQueryKey,
  updateMemoNoteMutation,
} from "../api/@tanstack/react-query.gen";

/** 物件の家に、自分が残したメモ。 */
export function useMemos(propertyId: number) {
  const path = { property_id: propertyId };
  const queryClient = useQueryClient();
  const { data: memos = [], isLoadingError } = useQuery(
    listMemosOptions({ path }),
  );

  function change(next: (memos: MemoDetail[]) => MemoDetail[]) {
    queryClient.setQueryData<MemoDetail[]>(
      listMemosQueryKey({ path }),
      (current = []) => next(current),
    );
  }
  const creation = useMutation({
    ...createMemoMutation(),
    onSuccess: (memo) => change((current) => [...current, memo]),
  });
  const rewriting = useMutation({
    ...updateMemoNoteMutation(),
    onSuccess: (memo) =>
      change((current) =>
        current.map((one) => {
          if (one.id === memo.id) return memo;
          return one;
        }),
      ),
  });
  const deletion = useMutation({
    ...deleteMemoMutation(),
    onSuccess: (_, { path: { memo_id } }) =>
      change((current) => current.filter(({ id }) => id !== memo_id)),
  });
  return { memos, isLoadingError, creation, rewriting, deletion };
}
