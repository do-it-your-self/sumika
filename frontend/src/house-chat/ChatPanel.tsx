import { PenLine } from "lucide-react";
import { useRef } from "react";
import { Link } from "react-router";
import type { DocumentPage } from "../api";
import { CircledPlaces } from "../circling/CircledPlaces";
import type { Circling } from "../circling/use-circling";
import { Answer } from "./Answer";
import { Question } from "./Question";
import { QuestionForm } from "./QuestionForm";
import type { Conversation } from "./use-conversation";
import { useFollowEnd } from "./use-follow-end";
import { useKeepFocus } from "./use-keep-focus";

const EXAMPLES = ["窓の大きさは？", "窓の下に家具を置ける？", "ドアの幅は？"];

interface ChatPanelProps {
  conversation: Conversation;
  circling: Circling;
  canCircle: boolean;
  onVisitObject: (objectId: number) => void;
  onOpenPage: (page: DocumentPage) => void;
}

/** 質問と答えの一覧と、質問の入力欄。 */
export function ChatPanel({
  conversation,
  circling,
  canCircle,
  onVisitObject,
  onOpenPage,
}: ChatPanelProps) {
  const { exchanges, isAnswering, ask, stop, askAgain } = conversation;
  const listRef = useRef<HTMLDivElement>(null);
  useFollowEnd(listRef, exchanges, exchanges.length);
  const rememberFocus = useKeepFocus(listRef);

  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: 操作を受けるのではなく、中で選ばれたものを覚える
    <div
      onFocus={rememberFocus}
      className="flex h-full flex-col rounded-2xl bg-panel text-sm/relaxed"
    >
      <div
        ref={listRef}
        role="log"
        aria-label="質問と答え"
        // biome-ignore lint/a11y/noNoninteractiveTabindex: キーボードで選んで、矢印キーで読み進める
        tabIndex={0}
        aria-busy={isAnswering}
        className="grid min-h-0 flex-1 content-start gap-6 overflow-y-auto overscroll-contain rounded-t-2xl p-4 -outline-offset-2"
      >
        {exchanges.map((exchange) => (
          <div key={exchange.id} className="grid gap-4">
            <div className="grid justify-items-end gap-2">
              <Question>{exchange.question}</Question>
              {exchange.circled && (
                <CircledPlaces places={exchange.circled.places} />
              )}
            </div>
            <Answer
              exchange={exchange}
              isLatest={exchange === exchanges.at(-1)}
              onStop={stop}
              onAskAgain={askAgain}
              onVisitObject={onVisitObject}
              onOpenPage={onOpenPage}
            />
          </div>
        ))}
      </div>
      <div className="grid min-h-0 gap-3 overflow-y-auto p-4 pt-2">
        {exchanges.length === 0 && (
          <>
            <Link
              to="/conversations"
              className="justify-self-start leading-10 underline"
            >
              過去の会話を見る
            </Link>
            <Examples onAsk={ask} />
          </>
        )}
        <CirclingRow circling={circling} canCircle={canCircle} />
        <QuestionForm isAnswering={isAnswering} onAsk={ask} />
        <p className="text-white/70 text-xs">
          AI が答えます。答えが間違っていることもあります。
        </p>
      </div>
    </div>
  );
}

/** 次の質問に付ける囲みと、囲み始めるボタン。 */
function CirclingRow({
  circling,
  canCircle,
}: Pick<ChatPanelProps, "circling" | "canCircle">) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <button
        type="button"
        disabled={!canCircle}
        onClick={circling.start}
        className="flex items-center gap-1.5 rounded-lg bg-field px-3 py-2 disabled:opacity-60"
      >
        <PenLine aria-hidden="true" className="size-4" />
        画面を囲んで聞く
      </button>
      {circling.view && (
        <CircledPlaces
          places={circling.view.places}
          onRemove={circling.remove}
        />
      )}
    </div>
  );
}

/** 質問の例。押すと、そのまま質問する。 */
function Examples({ onAsk }: { onAsk: (question: string) => void }) {
  return (
    <ul className="flex flex-wrap gap-2">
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
