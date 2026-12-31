import { Headset } from "lucide-react";
import { type ReactNode, useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { HEADER_BUTTON } from "../viewing/panel-header";
import { InquiryPanel } from "./InquiryPanel";
import { useOwnInquiry } from "./use-own-inquiry";

interface InquirySwitchProps {
  propertyId: number;
  /** 内見用の URL から開いている */
  isVisitor: boolean;
  isInquiring: boolean;
  onSwitch: (isInquiring: boolean) => void;
  /** 問い合わせに切り替えるボタンを置く所（チャットの見出しの中） */
  buttonPlace: HTMLElement | null;
  /** AI とのチャット */
  children: ReactNode;
}

/** AI とのチャットと、担当者への問い合わせを切り替える。書きかけの文は、どちらも残る。 */
export function InquirySwitch({
  propertyId,
  isVisitor,
  isInquiring,
  onSwitch,
  buttonPlace,
  children,
}: InquirySwitchProps) {
  const inquiry = useOwnInquiry(propertyId);
  const openRef = useRef<HTMLButtonElement>(null);
  const backRef = useRef<HTMLButtonElement>(null);
  const wasInquiring = useRef(isInquiring);

  // 切り替えた先のボタンを選ぶ
  useEffect(() => {
    if (isInquiring === wasInquiring.current) return;
    wasInquiring.current = isInquiring;
    if (isInquiring) backRef.current?.focus({ preventScroll: true });
    else openRef.current?.focus({ preventScroll: true });
  }, [isInquiring]);

  function toggle() {
    if (isInquiring) {
      onSwitch(false);
      return;
    }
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
          <button
            ref={openRef}
            type="button"
            aria-label={name}
            title={name}
            aria-pressed={isInquiring}
            onClick={toggle}
            className={`relative ${HEADER_BUTTON}`}
          >
            <Headset aria-hidden="true" className="size-5" />
            {hasReply && !isInquiring && (
              <span
                aria-hidden="true"
                className="absolute top-2 right-2 size-2 rounded-full bg-alert"
              />
            )}
          </button>,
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
          backRef={backRef}
          onBack={() => onSwitch(false)}
        />
      </div>
    </>
  );
}
