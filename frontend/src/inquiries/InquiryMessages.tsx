import type { InquiryMessageDetail } from "../api";
import { describeTime } from "../describe-time";
import { MessageAttachments, type OpenAttachment } from "./Attachments";

type Sender = InquiryMessageDetail["sender"];

const NAMES: Record<Sender, string> = {
  viewer: "問い合わせた人",
  company: "担当者",
};

interface InquiryMessagesProps {
  messages: InquiryMessageDetail[];
  /** 見ている人の側。右に寄せる */
  reader: Sender;
  /** 添えたファイルか、引用したメモを押したとき */
  onOpen: OpenAttachment;
}

/** 問い合わせと返信。古い順に並べる。 */
export function InquiryMessages({
  messages,
  reader,
  onOpen,
}: InquiryMessagesProps) {
  return (
    <ol className="grid gap-4">
      {messages.map(({ id, sender, body, files, memos, created_at }) => {
        const isOwn = sender === reader;
        let name = NAMES[sender];
        if (isOwn) name = "自分";
        return (
          <li
            key={id}
            data-own={isOwn}
            className="group mr-10 grid justify-items-start gap-1 data-[own=true]:mr-0 data-[own=true]:ml-10 data-[own=true]:justify-items-end"
          >
            <p className="flex gap-2 text-foreground/70 text-xs">
              <span className="group-data-[own=true]:sr-only">{name}</span>
              <time dateTime={created_at}>{describeTime(created_at)}</time>
            </p>
            {body && (
              <p className="wrap-anywhere whitespace-pre-wrap rounded-2xl border border-line bg-panel px-3.5 py-2 group-data-[own=true]:border-own-message group-data-[own=true]:bg-own-message">
                {body}
              </p>
            )}
            <MessageAttachments files={files} memos={memos} onOpen={onOpen} />
          </li>
        );
      })}
    </ol>
  );
}
