import { useRef } from "react";
import { Answer } from "./Answer";
import { QuestionForm } from "./QuestionForm";
import type { Conversation } from "./use-conversation";
import { useFollowEnd } from "./use-follow-end";

const EXAMPLES = ["窓の大きさは？", "窓の下に家具を置ける？", "ドアの幅は？"];

interface ChatPanelProps {
  conversation: Conversation;
  onVisitObject: (objectId: number) => void;
}

/** 質問と答えの一覧と、質問の入力欄。 */
export function ChatPanel({ conversation, onVisitObject }: ChatPanelProps) {
  const { exchanges, isAnswering, ask, stop, askAgain } = conversation;
  const listRef = useRef<HTMLDivElement>(null);
  useFollowEnd(listRef, exchanges, exchanges.length);

  return (
    <div className="flex h-full flex-col rounded-2xl bg-panel text-sm/relaxed">
      <div
        ref={listRef}
        role="log"
        aria-busy={isAnswering}
        className="grid min-h-0 flex-1 content-start gap-6 overflow-y-auto overscroll-contain p-4"
      >
        {exchanges.map((exchange) => (
          <div key={exchange.id} className="grid gap-4">
            <p className="wrap-anywhere ml-10 justify-self-end whitespace-pre-wrap rounded-2xl bg-field px-3.5 py-2">
              {exchange.question}
            </p>
            <Answer
              exchange={exchange}
              isLatest={exchange === exchanges.at(-1)}
              onStop={stop}
              onAskAgain={askAgain}
              onVisitObject={onVisitObject}
            />
          </div>
        ))}
      </div>
      <div className="grid gap-3 p-4 pt-2">
        {exchanges.length === 0 && <Examples onAsk={ask} />}
        <QuestionForm isAnswering={isAnswering} onAsk={ask} />
      </div>
    </div>
  );
}

/** 質問の例。押すと、そのまま質問する。 */
function Examples({ onAsk }: { onAsk: (question: string) => void }) {
  return (
    <ul className="grid justify-items-start gap-2">
      {EXAMPLES.map((example) => (
        <li key={example}>
          <button
            type="button"
            onClick={() => onAsk(example)}
            className="rounded-lg bg-field px-3.5 py-2"
          >
            {example}
          </button>
        </li>
      ))}
    </ul>
  );
}
