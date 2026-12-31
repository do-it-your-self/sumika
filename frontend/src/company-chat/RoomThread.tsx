import { useRef } from "react";
import type { InquiryRoom } from "../api";
import { BackLink } from "../back-arrow/BackArrow";
import { useFollowEnd } from "../house-chat/use-follow-end";
import type { OpenAttachment } from "../inquiries/Attachments";
import { InquiryForm } from "../inquiries/InquiryForm";
import { InquiryMessages } from "../inquiries/InquiryMessages";
import { COLUMN_HEADER } from "./column-header";
import { useReply } from "./use-inquiry-rooms";

interface RoomThreadProps {
  room: InquiryRoom;
  /** 添えられたファイルか、引用されたメモを押したとき */
  onOpen: OpenAttachment;
}

/** 1 つの物件の、問い合わせと返信のやり取りと、返信の欄。 */
export function RoomThread({ room, onOpen }: RoomThreadProps) {
  const listRef = useRef<HTMLDivElement>(null);
  useFollowEnd(listRef, room.messages, room.messages.length);
  const reply = useReply(room.property_id);

  return (
    <section
      aria-labelledby="room-heading"
      className="flex h-full min-h-0 min-w-0 flex-1 flex-col text-sm/relaxed"
    >
      <div className={COLUMN_HEADER}>
        {/* 広い画面では、物件の一覧が横に出ている */}
        <BackLink to="/chat" name="物件の一覧へ戻る" className="md:hidden" />
        <h2 id="room-heading" className="truncate font-bold text-base">
          {room.property_name}
        </h2>
      </div>
      <div
        ref={listRef}
        role="log"
        aria-label="問い合わせと返信"
        // biome-ignore lint/a11y/noNoninteractiveTabindex: キーボードで選んで、矢印キーで読み進める
        tabIndex={0}
        className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 pt-3 -outline-offset-2"
      >
        <InquiryMessages
          messages={room.messages}
          reader="company"
          onOpen={onOpen}
        />
      </div>
      {/* 返信の欄は、列の左右の端まで広がり、上の 2 つの角だけが丸い台に載せ、その上辺でやり取りと区切る。
          台の左右と下の線は、カードの枠線と、右の列との縦線に 1px 重ねて、線が太くならないようにする */}
      <div className="-mx-px -mb-px mt-2 rounded-t-[24px] rounded-b-[18px] border border-line border-b-0 p-2.5 xl:rounded-br-none">
        {room.can_reply && (
          <InquiryForm label="返信を書く" action="返信する" onSend={reply} />
        )}
        {!room.can_reply && (
          <p className="text-foreground/70">
            内見用の URL が無効なので、返信しても相手は読めません。
          </p>
        )}
      </div>
    </section>
  );
}
