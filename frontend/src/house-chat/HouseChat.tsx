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
  /** 今の画面を囲み始められるか */
  canCircle: boolean;
  /** 答えに出てきた物を選んだとき */
  onVisitObject: (objectId: number) => void;
}

/**
 * 家について質問するチャット。家の表示と並べて置く。
 * 閉じている間も、会話は残り、答えの続きも届く。
 */
export function HouseChat({
  propertyId,
  viewpointRef,
  circling,
  canCircle,
  onVisitObject,
}: HouseChatProps) {
  const conversation = useConversation(propertyId, viewpointRef, circling.view);
  const [isOpen, setIsOpen] = useState(hasRoomForChat);
  const [openPage, setOpenPage] = useState<DocumentPage>();

  return (
    <>
      <button
        type="button"
        aria-expanded={isOpen}
        onClick={() => setIsOpen(!isOpen)}
        // 物件の名前の下に並べる
        className="absolute top-16 left-4 rounded-full bg-panel px-4 py-2.5 text-sm"
      >
        {describeToggle(isOpen)}
      </button>
      <section
        aria-label="チャット"
        hidden={!isOpen}
        className="h-3/5 shrink-0 p-3 landscape:h-full landscape:w-96"
      >
        <ChatPanel
          conversation={conversation}
          circling={circling}
          canCircle={canCircle}
          onVisitObject={onVisitObject}
          onOpenPage={setOpenPage}
        />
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

function describeToggle(isOpen: boolean) {
  if (isOpen) return "チャットを閉じる";
  return "チャットを開く";
}
