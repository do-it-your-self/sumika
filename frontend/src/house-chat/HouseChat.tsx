import { useState } from "react";
import { ChatPanel } from "./ChatPanel";
import { useConversation } from "./use-conversation";

interface HouseChatProps {
  propertyId: number;
  /** 答えに出てきた物を選んだとき */
  onVisitObject: (objectId: number) => void;
}

/**
 * 家について質問するチャット。家の表示と並べて置く。
 * 閉じている間も、会話は残り、答えの続きも届く。
 */
export function HouseChat({ propertyId, onVisitObject }: HouseChatProps) {
  const conversation = useConversation(propertyId);
  const [isOpen, setIsOpen] = useState(hasRoomForChat);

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
        <ChatPanel conversation={conversation} onVisitObject={onVisitObject} />
      </section>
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
