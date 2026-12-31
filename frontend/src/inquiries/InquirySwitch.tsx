import { BotMessageSquare, Headset } from "lucide-react";
import type { ReactNode } from "react";
import { createPortal } from "react-dom";
import { InquiryPanel } from "./InquiryPanel";
import { useOwnInquiry } from "./use-own-inquiry";

/** 切り替えの 2 つのボタンの見た目。選んでいる方を、茶色にする */
const SEGMENT =
  "relative grid size-9 place-content-center rounded-full not-aria-pressed:hover:bg-foreground/10 aria-pressed:bg-accent aria-pressed:text-background";

interface InquirySwitchProps {
  propertyId: number;
  /** 内見用の URL から開いている */
  isVisitor: boolean;
  isInquiring: boolean;
  onSwitch: (isInquiring: boolean) => void;
  /** 切り替えのボタンを置く所（チャットの見出しの中） */
  buttonPlace: HTMLElement | null;
  /** AI とのチャット */
  children: ReactNode;
}

/**
 * AI とのチャットと、担当者への問い合わせを、見出しの 2 つのボタンで切り替える。
 * 書きかけの文は、どちらも残る。
 */
export function InquirySwitch({
  propertyId,
  isVisitor,
  isInquiring,
  onSwitch,
  buttonPlace,
  children,
}: InquirySwitchProps) {
  const inquiry = useOwnInquiry(propertyId);

  function showInquiry() {
    if (isInquiring) return;
    // 内見している間に届いた返信も出す
    inquiry.refetch();
    onSwitch(true);
  }

  // 読んだかどうかは分からないので、次に書くまで、返信ありにする
  const hasReply = inquiry.messages.at(-1)?.sender === "company";
  let name = "担当者に問い合わせる";
  if (inquiry.messages.length > 0) name = "担当者とのやり取りを見る";
  if (hasReply) name = "担当者から返信があります";

  return (
    <>
      {buttonPlace &&
        createPortal(
          <fieldset
            aria-label="チャットの相手"
            className="flex gap-0.5 rounded-full bg-field p-[3px]"
          >
            <button
              type="button"
              aria-label="AI チャット"
              title="AI チャット"
              aria-pressed={!isInquiring}
              onClick={() => onSwitch(false)}
              className={SEGMENT}
            >
              <BotMessageSquare aria-hidden="true" className="size-5" />
            </button>
            <button
              type="button"
              aria-label={name}
              title={name}
              aria-pressed={isInquiring}
              onClick={showInquiry}
              className={SEGMENT}
            >
              <Headset aria-hidden="true" className="size-5" />
              {hasReply && !isInquiring && (
                <span
                  aria-hidden="true"
                  className="absolute top-1.5 right-1.5 size-2 rounded-full bg-alert"
                />
              )}
            </button>
          </fieldset>,
          buttonPlace,
        )}
      <div hidden={isInquiring} className="h-full">
        {children}
      </div>
      <div hidden={!isInquiring} className="h-full">
        <InquiryPanel
          propertyId={propertyId}
          inquiry={inquiry}
          isVisitor={isVisitor}
          isShown={isInquiring}
        />
      </div>
    </>
  );
}
