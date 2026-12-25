import { MessageCircle, Minus } from "lucide-react";
import { type RefObject, useState } from "react";
import type { DocumentPage } from "../api";
import type { Circling } from "../circling/use-circling";
import type { Viewpoint } from "../house-viewer/viewpoint";
import { ChatPanel } from "./ChatPanel";
import { SourcePage } from "./SourcePage";
import { useConversation } from "./use-conversation";

interface HouseChatProps {
  propertyId: number;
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
  viewpointRef,
  circling,
  isHouseHeld,
  onVisitObject,
}: HouseChatProps) {
  const conversation = useConversation(propertyId, viewpointRef, circling.view);
  const [isOpen, setIsOpen] = useState(hasRoomForChat);
  const [openPage, setOpenPage] = useState<DocumentPage>();
  // 書いたり囲んだりする間は、家の下半分を覆わない
  // 囲み終えたら、続けて質問できるように開く
  const [wasCircling, setWasCircling] = useState(circling.isActive);
  if (circling.isActive !== wasCircling) {
    setWasCircling(circling.isActive);
    if (!isHouseHeld && circling.view) setIsOpen(true);
  }
  const isSetAside = isHouseHeld && coversHouse();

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
        id="house-chat"
        aria-label="チャット"
        data-open={isOpen || undefined}
        hidden={isSetAside}
        className={`pointer-events-auto flex flex-col rounded-2xl bg-panel shadow-md text-sm portrait:mt-auto [&[hidden]]:hidden ${size}`}
      >
        <ToggleButton isOpen={isOpen} onClick={() => setIsOpen(!isOpen)} />
        <div hidden={!isOpen} className="min-h-0 flex-1">
          <ChatPanel
            conversation={conversation}
            circling={circling}
            onVisitObject={visitObject}
            onOpenPage={setOpenPage}
          />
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
  onClick: () => void;
}

/** 開いている間は、右上の横棒。たたむと、開くボタンだけが残る。 */
function ToggleButton({ isOpen, onClick }: ToggleButtonProps) {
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
          チャット
        </>
      )}
    </button>
  );
}
