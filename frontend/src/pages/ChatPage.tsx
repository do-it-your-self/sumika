import { PanelLeftClose, PanelLeftOpen, StickyNote } from "lucide-react";
import { useState } from "react";
import { useParams } from "react-router";
import type { InquiryFileDetail } from "../api";
import { COLUMN_HEADER } from "../company-chat/column-header";
import { RoomAttachments } from "../company-chat/RoomAttachments";
import { RoomList } from "../company-chat/RoomList";
import { RoomThread } from "../company-chat/RoomThread";
import { useAttachmentsPanel } from "../company-chat/use-attachments-panel";
import { useCollapsedRooms } from "../company-chat/use-collapsed-rooms";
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
 * 物件の一覧は、見出しのボタンで、ボタンだけの幅にたためる。
 * メモとファイルの列は、閉じられ、左の仕切りをドラッグして幅を変えられる。
 * 添えられたファイルは、メモとファイルの列が出ている広い画面では、その列いっぱいに開く。
 * 列が出ない狭い画面と、引用されたメモは、ダイアログで開く。
 * 狭いときは、一覧かやり取りの片方だけを出し、右の列は出さない。一覧をたたむボタンも出さない。
 */
export function ChatPage() {
  const { propertyId } = useParams();
  const rooms = useInquiryRooms();
  const chosen = rooms.data?.find(
    (room) => room.property_id === Number(propertyId),
  );
  const [opened, setOpened] = useState<Attachment>();
  // 列の中で開いているファイル。物件を替えたら出さない
  const [viewing, setViewing] = useState<{
    propertyId: number;
    file: InquiryFileDetail;
  }>();
  const { isCollapsed, toggle } = useCollapsedRooms();
  const attachments = useAttachmentsPanel();
  let viewingFile: InquiryFileDetail | undefined;
  if (chosen && viewing?.propertyId === chosen.property_id) {
    viewingFile = viewing.file;
  }

  function open(attachment: Attachment) {
    if (attachment.kind === "file" && chosen && showsSideColumn()) {
      attachments.open();
      setViewing({ propertyId: chosen.property_id, file: attachment.file });
      return;
    }
    setOpened(attachment);
  }

  function closeSideColumn() {
    setViewing(undefined);
    attachments.close();
  }
  let toggleName = "物件の一覧をたたむ";
  let ToggleIcon = PanelLeftClose;
  if (isCollapsed) {
    toggleName = "物件の一覧を広げる";
    ToggleIcon = PanelLeftOpen;
  }

  return (
    <AttachmentSourceContext value={companySource}>
      {/*
        いちばん後ろの背景は、画面の枠の余白（24px）まで広げて、ほかの画面の地より少し暗くする。
        余白は上下左右とも、列のあいだ（16px）にそろえる
      */}
      <div className="-m-4 bg-paper-dim p-4 sm:-m-6">
        {/* 高さは、画面から、ヘッダー（60px）とメニュー（53px）と上下の余白（16px ずつ）を引いたもの */}
        <div
          data-collapsed={isCollapsed}
          className="grid h-[calc(100dvh-145px)] max-sm:h-[calc(100dvh-14.5rem)] min-h-96 grid-rows-[minmax(0,1fr)] gap-4 md:grid-cols-[18rem_minmax(0,1fr)] md:data-[collapsed=true]:grid-cols-[3rem_minmax(0,1fr)]"
        >
          <div
            data-chosen={propertyId !== undefined}
            data-collapsed={isCollapsed}
            className="group flex min-h-0 min-w-0 flex-col overflow-hidden rounded-[18px] border border-line bg-panel data-[chosen=true]:max-md:hidden"
          >
            <div
              className={`${COLUMN_HEADER} md:group-data-[collapsed=true]:justify-center md:group-data-[collapsed=true]:border-b-0 md:group-data-[collapsed=true]:px-0`}
            >
              <button
                type="button"
                aria-label={toggleName}
                title={toggleName}
                aria-expanded={!isCollapsed}
                aria-controls="chat-rooms"
                onClick={toggle}
                // アイコンの左端を、下の物件の名前の左端にそろえる
                className="-ml-2 grid size-8 shrink-0 place-items-center rounded-lg hover:bg-foreground/10 max-md:hidden md:group-data-[collapsed=true]:ml-0"
              >
                <ToggleIcon aria-hidden="true" className="size-[18px]" />
              </button>
              <h1 className="md:group-data-[collapsed=true]:hidden">
                チャット
              </h1>
            </div>
            <div
              id="chat-rooms"
              className="flex min-h-0 flex-col md:group-data-[collapsed=true]:hidden"
            >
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
          </div>
          {/* やり取りと、メモとファイルの列は、1 枚のカードにして、縦の線で区切る。
            カードは背景とほぼ同じ白なので、枠の線で見分けられるようにする */}
          {chosen && (
            <div
              data-side={attachments.isOpen}
              // やり取りの背景と返信の欄の台を、カードの丸い角で切る。台の左右と下の線は、カードの枠線の下に隠れる
              className="group/card relative flex min-h-0 min-w-0 overflow-hidden rounded-[18px] border border-line bg-panel"
            >
              {/* 物件を替えたら、書きかけの返信を持ち越さない */}
              <RoomThread
                key={chosen.property_id}
                room={chosen}
                onOpen={open}
              />
              {attachments.isOpen && (
                <RoomAttachments
                  room={chosen}
                  onOpen={open}
                  width={attachments.width}
                  onResize={attachments.resize}
                  onClose={closeSideColumn}
                  viewing={viewingFile}
                  onBack={() => setViewing(undefined)}
                />
              )}
              {!attachments.isOpen && (
                <button
                  type="button"
                  aria-label="メモとファイルを開く"
                  title="メモとファイルを開く"
                  onClick={attachments.open}
                  className="absolute top-1.5 right-2 grid size-8 place-items-center rounded-lg bg-panel hover:bg-field max-xl:hidden"
                >
                  <StickyNote aria-hidden="true" className="size-[18px]" />
                </button>
              )}
            </div>
          )}
        </div>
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

/** メモとファイルの列が出る幅（xl、1280px 以上）か。 */
function showsSideColumn() {
  return window.matchMedia?.("(min-width: 80rem)").matches === true;
}
