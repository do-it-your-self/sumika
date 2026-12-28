import { type ReactNode, useEffect, useRef } from "react";
import { InquiryPanel } from "./InquiryPanel";
import { useOwnInquiry } from "./use-own-inquiry";

interface InquirySwitchProps {
  propertyId: number;
  /** 内見用の URL から開いている */
  isVisitor: boolean;
  isInquiring: boolean;
  onSwitch: (isInquiring: boolean) => void;
  /** AI とのチャット。渡したボタンを、中に置く */
  children: (inquiryButton: ReactNode) => ReactNode;
}

/** AI とのチャットと、担当者への問い合わせを切り替える。書きかけの文は、どちらも残る。 */
export function InquirySwitch({
  propertyId,
  isVisitor,
  isInquiring,
  onSwitch,
  children,
}: InquirySwitchProps) {
  const inquiry = useOwnInquiry(propertyId);
  const openRef = useRef<HTMLButtonElement>(null);
  const backRef = useRef<HTMLButtonElement>(null);
  const wasInquiring = useRef(isInquiring);

  // 押したボタンは隠れるので、代わりに、切り替えた先のボタンを選ぶ
  useEffect(() => {
    if (isInquiring === wasInquiring.current) return;
    wasInquiring.current = isInquiring;
    if (isInquiring) backRef.current?.focus({ preventScroll: true });
    else openRef.current?.focus({ preventScroll: true });
  }, [isInquiring]);

  function open() {
    // 内見している間に届いた返信も出す
    inquiry.refetch();
    onSwitch(true);
  }

  let name = "担当者に問い合わせる";
  if (inquiry.messages.length > 0) name = "担当者とのやり取りを見る";
  // 読んだかどうかは分からないので、次に書くまで、この文のままにする
  if (inquiry.messages.at(-1)?.sender === "company") {
    name = "担当者から返信があります";
  }
  return (
    <>
      <div hidden={isInquiring} className="h-full">
        {children(
          <button
            ref={openRef}
            type="button"
            onClick={open}
            className="justify-self-start leading-10 underline"
          >
            {name}
          </button>,
        )}
      </div>
      <div hidden={!isInquiring} className="h-full">
        <InquiryPanel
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
