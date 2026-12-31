import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type InquiryRoom, replyToInquiry } from "../api";
import {
  listInquiryRoomsOptions,
  listInquiryRoomsQueryKey,
} from "../api/@tanstack/react-query.gen";
import type { MessageDraft } from "../inquiries/InquiryForm";
import { retryUnlessAnswered } from "../query-client";

/** 会社の物件に届いた問い合わせ。「チャット」の画面と、メニューの件数で使う。 */
export function useInquiryRooms() {
  return useQuery({
    ...listInquiryRoomsOptions(),
    retry: retryUnlessAnswered,
  });
}

/** 返信を送って、一覧に足す。 */
export function useReply(propertyId: number) {
  const queryClient = useQueryClient();

  return async ({ body, files }: MessageDraft) => {
    const { data: sent } = await replyToInquiry({
      path: { property_id: propertyId },
      body: { body, files },
      throwOnError: true,
    });
    const queryKey = listInquiryRoomsQueryKey();
    // 送る前に始めた読み込みの結果で、送った返信が消えないようにする
    await queryClient.cancelQueries({ queryKey });
    queryClient.setQueryData<InquiryRoom[]>(queryKey, (rooms) =>
      rooms?.map((room) => {
        if (room.property_id !== propertyId) return room;
        const others = room.messages.filter(({ id }) => id !== sent.id);
        return { ...room, messages: [...others, sent] };
      }),
    );
    // まだ返信していない数は、読み直して合わせる
    queryClient.invalidateQueries({ queryKey });
  };
}
