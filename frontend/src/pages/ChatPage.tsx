import { useParams } from "react-router";
import { RoomList } from "../company-chat/RoomList";
import { RoomThread } from "../company-chat/RoomThread";
import { useInquiryRooms } from "../company-chat/use-inquiry-rooms";
import { readReason } from "../property-documents/explain-failure";

/** 不動産会社の担当者が、問い合わせを読んで返信する画面。狭いときは、一覧かやり取りの片方だけを出す。 */
export function ChatPage() {
  const { propertyId } = useParams();
  const rooms = useInquiryRooms();
  const chosen = rooms.data?.find(
    (room) => room.property_id === Number(propertyId),
  );

  return (
    <div className="grid h-[calc(100dvh-10.5rem)] max-sm:h-[calc(100dvh-14.5rem)] min-h-96 max-w-6xl grid-rows-[minmax(0,1fr)] gap-4 md:grid-cols-[18rem_1fr]">
      <div
        data-chosen={propertyId !== undefined}
        className="flex min-h-0 min-w-0 flex-col gap-4 data-[chosen=true]:max-md:hidden"
      >
        <h1 className="font-bold text-2xl">チャット</h1>
        {rooms.isLoadingError && (
          <p role="alert" className="text-alert">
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
      {/* 物件を替えたら、書きかけの返信を持ち越さない */}
      {chosen && <RoomThread key={chosen.property_id} room={chosen} />}
    </div>
  );
}
