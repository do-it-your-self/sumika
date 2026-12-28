import { useDroppable } from "@dnd-kit/core";
import { MessageCircle, Minus } from "lucide-react";
import { type RefObject, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import type { ConversationDetail, DocumentPage } from "../api";
import type { Circling } from "../circling/use-circling";
import type { Viewpoint } from "../house-viewer/viewpoint";
import { InquirySwitch } from "../inquiries/InquirySwitch";
import { ToolButton } from "../viewing/ToolButton";
import { ChatPanel } from "./ChatPanel";
import { SourcePage } from "./SourcePage";
import { useConversation } from "./use-conversation";

interface HouseChatProps {
  propertyId: number;
  /** 内見用の URL から開いている */
  isVisitor?: boolean;
  /** 続ける会話。無ければ、新しく始める */
  savedConversation?: ConversationDetail;
  /** 今の視点。質問と一緒に残す */
  viewpointRef: RefObject<Viewpoint>;
  circling: Circling;
  /** 答えに出てきた物を選んだとき */
  onVisitObject: (objectId: number) => void;
  /** 開閉のボタンを置く所（ツールバーの中） */
  buttonPlace: HTMLElement | null;
}

/**
 * 家について質問するチャット。家の表示に重ねて置く。
 * たたんだ状態で始まる。たたんでいる間も、会話は残り、答えの続きも届く。
 */
export function HouseChat({
  propertyId,
  isVisitor = false,
  savedConversation,
  viewpointRef,
  circling,
  onVisitObject,
  buttonPlace,
}: HouseChatProps) {
  const conversation = useConversation(
    propertyId,
    viewpointRef,
    circling.quoted,
    savedConversation,
  );
  const [isOpen, setIsOpen] = useState(false);
  const [isInquiring, setIsInquiring] = useState(false);
  const [openPage, setOpenPage] = useState<DocumentPage>();

  // 囲みを引用したら、続けて質問を書けるようにする
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const { quoteCount } = circling;
  const [lastQuoteCount, setLastQuoteCount] = useState(quoteCount);
  if (quoteCount !== lastQuoteCount) {
    setLastQuoteCount(quoteCount);
    setIsOpen(true);
    setIsInquiring(false);
  }
  useEffect(() => {
    if (quoteCount > 0) inputRef.current?.focus({ preventScroll: true });
  }, [quoteCount]);

  // 囲みを置く所。開いている間はチャット、たたんでいる間はツールバーのボタン
  const { setNodeRef, active, isOver } = useDroppable({ id: "house-chat" });
  let panelRef: typeof setNodeRef | undefined;
  let buttonRef: typeof setNodeRef | undefined;
  if (isOpen) panelRef = setNodeRef;
  else buttonRef = setNodeRef;

  function visitObject(objectId: number) {
    if (coversHouse()) setIsOpen(false);
    onVisitObject(objectId);
  }

  return (
    <>
      <section
        ref={panelRef}
        id="house-chat"
        aria-label="チャット"
        hidden={!isOpen}
        data-open={isOpen || undefined}
        data-droppable={active !== null || undefined}
        data-over={isOver || undefined}
        className="pointer-events-auto flex min-h-72 w-full flex-1 flex-col rounded-2xl bg-panel shadow-md text-sm outline-accent data-droppable:outline-3 data-droppable:outline-dashed data-over:outline-solid portrait:mt-auto portrait:h-[45dvh] portrait:max-w-md portrait:flex-none landscape:w-96 short:h-full short:min-h-0 short:w-88 short:flex-none"
      >
        <button
          type="button"
          aria-label="チャットをたたむ"
          title="チャットをたたむ"
          onClick={() => setIsOpen(false)}
          className="flex h-10 min-w-11 items-center justify-center self-end rounded-2xl px-3 hover:bg-foreground/10"
        >
          <Minus aria-hidden="true" className="size-5" />
        </button>
        <div className="min-h-0 flex-1">
          <InquirySwitch
            propertyId={propertyId}
            isVisitor={isVisitor}
            isInquiring={isInquiring}
            onSwitch={setIsInquiring}
          >
            {(inquiryButton) => (
              <ChatPanel
                conversation={conversation}
                circling={circling}
                hasHistory={!isVisitor}
                inquiryButton={inquiryButton}
                inputRef={inputRef}
                onVisitObject={visitObject}
                onOpenPage={setOpenPage}
              />
            )}
          </InquirySwitch>
        </div>
      </section>
      {buttonPlace &&
        createPortal(
          <ToolButton
            ref={buttonRef}
            icon={MessageCircle}
            label="チャット"
            aria-pressed={isOpen}
            data-droppable={(!isOpen && active !== null) || undefined}
            data-over={(!isOpen && isOver) || undefined}
            onClick={() => setIsOpen(!isOpen)}
          />,
          buttonPlace,
        )}
      {openPage && (
        <SourcePage page={openPage} onClose={() => setOpenPage(undefined)} />
      )}
    </>
  );
}

/** 開いたチャットが、家の表示の真ん中まで覆う。 */
function coversHouse() {
  return !window.matchMedia("(orientation: landscape) and (min-height: 30rem)")
    .matches;
}
