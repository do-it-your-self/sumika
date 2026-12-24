import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { MemoDetail } from "../api";
import {
  createMemoMutation,
  deleteMemoMutation,
  listMemosOptions,
  listMemosQueryKey,
} from "../api/@tanstack/react-query.gen";

/** メモを送っている間かを、ほかの送信と分けて調べるための印 */
export const CREATION_KEY = ["createMemo"];

/** 物件の家に、自分が残したメモ。 */
export function useMemos(propertyId: number) {
  const path = { property_id: propertyId };
  const queryClient = useQueryClient();
  const { data: memos = [], isLoadingError } = useQuery(
    listMemosOptions({ path }),
  );

  function update(change: (memos: MemoDetail[]) => MemoDetail[]) {
    queryClient.setQueryData<MemoDetail[]>(
      listMemosQueryKey({ path }),
      (current = []) => change(current),
    );
  }
  const creation = useMutation({
    ...createMemoMutation(),
    mutationKey: CREATION_KEY,
    onSuccess: (memo) => update((current) => [...current, memo]),
  });
  const deletion = useMutation({
    ...deleteMemoMutation(),
    onSuccess: (_, { path: { memo_id } }) =>
      update((current) => current.filter(({ id }) => id !== memo_id)),
  });
  return { memos, isLoadingError, creation, deletion };
}
