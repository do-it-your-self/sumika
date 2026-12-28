import { useDroppable } from "@dnd-kit/core";
import { MessageCircle, Minus } from "lucide-react";
import { type RefObject, useEffect, useRef, useState } from "react";
import type { ConversationDetail, DocumentPage } from "../api";
import type { Circling } from "../circling/use-circling";
import type { Viewpoint } from "../house-viewer/viewpoint";
import { InquirySwitch } from "../inquiries/InquirySwitch";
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
  /** 書いたり囲んだりするために、家の表示を止めている間 */
  isHouseHeld: boolean;
  /** 答えに出てきた物を選んだとき */
  onVisitObject: (objectId: number) => void;
}

/**
 * 家について質問するチャット。家の表示に重ねて置く。
 * たたんでいる間も、会話は残り、答えの続きも届く。
 */
export function HouseChat({
  propertyId,
  isVisitor = false,
  savedConversation,
  viewpointRef,
  circling,
  isHouseHeld,
  onVisitObject,
}: HouseChatProps) {
  const conversation = useConversation(
    propertyId,
    viewpointRef,
    circling.quoted,
    savedConversation,
  );
  const [isOpen, setIsOpen] = useState(hasRoomForChat);
  const [isInquiring, setIsInquiring] = useState(false);
  const [openPage, setOpenPage] = useState<DocumentPage>();
  // 書いたり囲んだりする間は、たたんで、家の下半分を覆わない。終えたら、元に戻す
  const [wasHeld, setWasHeld] = useState(isHouseHeld);
  const [reopens, setReopens] = useState(false);
  if (isHouseHeld !== wasHeld) {
    setWasHeld(isHouseHeld);
    const isSetAside = isHouseHeld && isOpen && coversHouse();
    setReopens(isSetAside);
    if (isSetAside) setIsOpen(false);
    if (reopens) setIsOpen(true);
  }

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

  // 囲みを置く所。たたんでいる間は、開くボタンに置く
  const { setNodeRef, active, isOver } = useDroppable({ id: "house-chat" });

  function visitObject(objectId: number) {
    if (coversHouse()) setIsOpen(false);
    onVisitObject(objectId);
  }

  // たたんでも、ボタンは同じ角に残す
  let size = "";
  if (isOpen) {
    size =
      "min-h-72 w-full flex-1 portrait:h-[45dvh] portrait:max-w-md portrait:flex-none landscape:w-96 short:h-full short:min-h-0 short:w-88 short:flex-none";
  }

  return (
    <>
      <section
        ref={setNodeRef}
        id="house-chat"
        aria-label="チャット"
        data-open={isOpen || undefined}
        data-droppable={active !== null || undefined}
        data-over={isOver || undefined}
        className={`pointer-events-auto flex flex-col rounded-2xl bg-panel shadow-md text-sm outline-accent data-droppable:outline-3 data-droppable:outline-dashed data-over:outline-solid portrait:mt-auto ${size}`}
      >
        <ToggleButton
          isOpen={isOpen}
          isDropTarget={active !== null}
          onClick={() => setIsOpen(!isOpen)}
        />
        <div hidden={!isOpen} className="min-h-0 flex-1">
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
      {openPage && (
        <SourcePage page={openPage} onClose={() => setOpenPage(undefined)} />
      )}
    </>
  );
}

/** チャットを開いたままでも、家の表示が狭くならない広さがある。 */
function hasRoomForChat() {
  return window.matchMedia("(min-width: 64rem)").matches;
}

/** 開いたチャットが、家の表示の真ん中まで覆う。 */
function coversHouse() {
  return !window.matchMedia("(orientation: landscape) and (min-height: 30rem)")
    .matches;
}

interface ToggleButtonProps {
  isOpen: boolean;
  /** 囲みを運んでいる間は true */
  isDropTarget: boolean;
  onClick: () => void;
}

/** 開いている間は、右上の横棒。たたむと、開くボタンだけが残る。 */
function ToggleButton({ isOpen, isDropTarget, onClick }: ToggleButtonProps) {
  let name = "チャット";
  if (isDropTarget) name = "ここに置いて質問";
  let action = "チャットを開く";
  if (isOpen) action = "チャットをたたむ";
  return (
    <button
      type="button"
      aria-label={action}
      title={action}
      aria-expanded={isOpen}
      onClick={onClick}
      className="flex h-10 min-w-11 items-center justify-center gap-2 self-end rounded-2xl px-3 hover:bg-foreground/10"
    >
      {isOpen && <Minus aria-hidden="true" className="size-5" />}
      {!isOpen && (
        <>
          <MessageCircle aria-hidden="true" className="size-5" />
          {name}
        </>
      )}
    </button>
  );
}
