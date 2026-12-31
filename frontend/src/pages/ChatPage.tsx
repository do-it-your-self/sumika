import { useState } from "react";
import { useParams } from "react-router";
import { COLUMN_HEADER } from "../company-chat/column-header";
import { RoomAttachments } from "../company-chat/RoomAttachments";
import { RoomList } from "../company-chat/RoomList";
import { RoomThread } from "../company-chat/RoomThread";
import { useInquiryRooms } from "../company-chat/use-inquiry-rooms";
import { AttachmentDialog } from "../inquiries/AttachmentDialog";
import type { Attachment } from "../inquiries/Attachments";
import {
  AttachmentSourceContext,
  companySource,
} from "../inquiries/attachment-source";
import { readReason } from "../property-documents/explain-failure";

/**
 * 不動産会社の担当者が、問い合わせを読んで返信する画面。
 * 左に物件の一覧、中央にやり取り、右に引用されたメモと添えられたファイルを出す。
 * 狭いときは、一覧かやり取りの片方だけを出し、右の列は出さない。
 */
export function ChatPage() {
  const { propertyId } = useParams();
  const rooms = useInquiryRooms();
  const chosen = rooms.data?.find(
    (room) => room.property_id === Number(propertyId),
  );
  const [opened, setOpened] = useState<Attachment>();

  return (
    <AttachmentSourceContext value={companySource}>
      <div className="grid h-[calc(100dvh-10.5rem)] max-sm:h-[calc(100dvh-14.5rem)] min-h-96 grid-rows-[minmax(0,1fr)] gap-4 md:grid-cols-[18rem_minmax(0,1fr)]">
        <div
          data-chosen={propertyId !== undefined}
          className="flex min-h-0 min-w-0 flex-col overflow-hidden rounded-[18px] border border-line bg-panel data-[chosen=true]:max-md:hidden"
        >
          <div className={COLUMN_HEADER}>
            <h1 className="font-bold text-2xl">チャット</h1>
          </div>
          {rooms.isLoadingError && (
            <p role="alert" className="px-4 py-3 text-alert">
              {readReason(rooms.error) ??
                "問い合わせを読み込めませんでした。時間をおいて、画面を読み込み直してください"}
            </p>
          )}
          {rooms.data && (
            <div className="min-h-0 overflow-y-auto">
              <RoomList rooms={rooms.data} />
            </div>
          )}
        </div>
        {/* やり取りと、メモとファイルの列は、1 枚のカードにして、縦の線で区切る。
            カードは背景とほぼ同じ白なので、枠の線で見分けられるようにする */}
        {chosen && (
          <div className="flex min-h-0 min-w-0 rounded-[18px] border border-line bg-panel">
            {/* 物件を替えたら、書きかけの返信を持ち越さない */}
            <RoomThread
              key={chosen.property_id}
              room={chosen}
              onOpen={setOpened}
            />
            <RoomAttachments room={chosen} onOpen={setOpened} />
          </div>
        )}
      </div>
      {opened && (
        <AttachmentDialog
          attachment={opened}
          onClose={() => setOpened(undefined)}
        />
      )}
    </AttachmentSourceContext>
  );
}
