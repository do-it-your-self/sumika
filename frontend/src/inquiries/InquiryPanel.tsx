import { useMemo, useRef, useState } from "react";
import { useFollowEnd } from "../house-chat/use-follow-end";
import { AttachmentDialog } from "./AttachmentDialog";
import type { Attachment } from "./Attachments";
import { AttachmentSourceContext, viewerSource } from "./attachment-source";
import type { PassedQuestion } from "./InquiryForm";
import { InquiryMessages } from "./InquiryMessages";
import { MemoQuoting } from "./MemoQuoting";
import type { OwnInquiry } from "./use-own-inquiry";

interface InquiryPanelProps {
  propertyId: number;
  inquiry: OwnInquiry;
  isShown: boolean;
  passedQuestion?: PassedQuestion;
}

/** 内見している人が、担当者に問い合わせて、返信を読む所。 */
export function InquiryPanel({
  propertyId,
  inquiry,
  isShown,
  passedQuestion,
}: InquiryPanelProps) {
  const listRef = useRef<HTMLDivElement>(null);
  useFollowEnd(listRef, inquiry.messages, isShown);
  const source = useMemo(() => viewerSource(propertyId), [propertyId]);
  const [opened, setOpened] = useState<Attachment>();

  return (
    <AttachmentSourceContext value={source}>
      <div className="flex h-full flex-col text-sm/relaxed">
        <div
          ref={listRef}
          role="log"
          aria-label="問い合わせと返信"
          // biome-ignore lint/a11y/noNoninteractiveTabindex: キーボードで選んで、矢印キーで読み進める
          tabIndex={0}
          className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 -outline-offset-2"
        >
          {inquiry.isLoadingError && (
            <p role="alert" className="text-alert">
              これまでの問い合わせを読み込めませんでした。時間をおいて、画面を読み込み直してください
            </p>
          )}
          <InquiryMessages
            messages={inquiry.messages}
            reader="viewer"
            onOpen={setOpened}
          />
        </div>
        <div className="overflow-x-hidden pt-2">
          <MemoQuoting
            propertyId={propertyId}
            label="担当者に聞きたいこと"
            action="送信"
            onSend={inquiry.send}
            passedQuestion={passedQuestion}
          />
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
