import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type InquiryMessageDetail, sendInquiryMessage } from "../api";
import {
  listOwnInquiryMessagesOptions,
  listOwnInquiryMessagesQueryKey,
} from "../api/@tanstack/react-query.gen";
import { retryUnlessAnswered } from "../query-client";
import type { MessageDraft } from "./InquiryForm";

export type OwnInquiry = ReturnType<typeof useOwnInquiry>;

/** 内見している人が送る文。自分のメモを引用できる。 */
export interface QuotingDraft extends MessageDraft {
  memoIds: number[];
}

/** 内見している人の、この物件への問い合わせと、担当者の返信。 */
export function useOwnInquiry(propertyId: number) {
  const queryClient = useQueryClient();
  const path = { property_id: propertyId };
  const queryKey = listOwnInquiryMessagesQueryKey({ path });
  const { data, isLoadingError, refetch } = useQuery({
    ...listOwnInquiryMessagesOptions({ path }),
    retry: retryUnlessAnswered,
  });

  async function send({ body, files, memoIds }: QuotingDraft) {
    const { data: sent } = await sendInquiryMessage({
      path,
      body: { body, files, memo_ids: memoIds },
      throwOnError: true,
    });
    // 送る前に始めた読み込みの結果で、送った文が消えないようにする
    await queryClient.cancelQueries({ queryKey });
    queryClient.setQueryData<InquiryMessageDetail[]>(
      queryKey,
      (messages = []) => [...messages.filter(({ id }) => id !== sent.id), sent],
    );
    queryClient.invalidateQueries({ queryKey });
  }

  return { messages: data ?? [], isLoadingError, refetch, send };
}
