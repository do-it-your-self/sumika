import { ArrowLeft } from "lucide-react";
import { type Ref, useRef } from "react";
import { useFollowEnd } from "../house-chat/use-follow-end";
import { InquiryForm } from "./InquiryForm";
import { InquiryMessages } from "./InquiryMessages";
import type { OwnInquiry } from "./use-own-inquiry";

interface InquiryPanelProps {
  inquiry: OwnInquiry;
  /** 内見用の URL から開いている */
  isVisitor: boolean;
  isShown: boolean;
  backRef: Ref<HTMLButtonElement>;
  onBack: () => void;
}

/** 内見している人が、担当者に問い合わせて、返信を読む所。 */
export function InquiryPanel({
  inquiry,
  isVisitor,
  isShown,
  backRef,
  onBack,
}: InquiryPanelProps) {
  const listRef = useRef<HTMLDivElement>(null);
  useFollowEnd(listRef, inquiry.messages, isShown);

  return (
    <div className="flex h-full flex-col text-sm/relaxed">
      <div className="flex flex-wrap items-center justify-between gap-x-3 px-4 pb-1">
        <button
          ref={backRef}
          type="button"
          onClick={onBack}
          className="flex items-center gap-1.5 leading-10 underline"
        >
          <ArrowLeft aria-hidden="true" className="size-4" />
          AI チャットに戻る
        </button>
        <h2 className="font-bold">担当者への問い合わせ</h2>
      </div>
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
        <InquiryMessages messages={inquiry.messages} reader="viewer" />
      </div>
      <div className="grid gap-2 p-4 pt-2">
        <p className="text-foreground/70 text-xs">
          返信はここに出ます。
          {isVisitor && "同じ URL を開いた人も、このやり取りを読めます。"}
        </p>
        <InquiryForm
          label="担当者に聞きたいこと"
          action="送信"
          onSend={inquiry.send}
        />
      </div>
    </div>
  );
}
