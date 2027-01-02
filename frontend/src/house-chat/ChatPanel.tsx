import { type RefObject, useEffect, useRef } from "react";
import type { DocumentPage } from "../api";
import { CircledPlaces } from "../circling/CircledPlaces";
import { ComposerTray } from "../composer-tray/ComposerTray";
import { Answer } from "./Answer";
import { Question } from "./Question";
import { QuestionForm } from "./QuestionForm";
import type { Conversation } from "./use-conversation";
import { useFollowEnd } from "./use-follow-end";
import { useKeepFocus } from "./use-keep-focus";

const EXAMPLES = ["窓の大きさは？", "窓の下に家具を置ける？", "ドアの幅は？"];

interface ChatPanelProps {
  conversation: Conversation;
  /** チャットが画面に出ている */
  isShown: boolean;
  /** 答えきれなかった質問を、担当者に問い合わせるとき */
  onInquire: (question: string) => void;
  onVisitObject: (objectId: number) => void;
  onOpenPage: (page: DocumentPage) => void;
}

/** 質問と答えの一覧と、質問の入力欄。 */
export function ChatPanel({
  conversation,
  isShown,
  onInquire,
  onVisitObject,
  onOpenPage,
}: ChatPanelProps) {
  const { exchanges, isAnswering, ask, stop, askAgain, earlier } = conversation;
  const listRef = useRef<HTMLDivElement>(null);
  // 開いたときに一番下から読めるように、隠れている間は、中身が無いものとして扱う。
  // この画面で質問したときは、上に戻っていても一番下まで送る
  const askedCount = exchanges.filter(({ id }) => id < 0).length;
  useFollowEnd(listRef, isShown && exchanges, askedCount, earlier.pageCount);
  const rememberFocus = useKeepFocus(listRef);

  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: 操作を受けるのではなく、中で選ばれたものを覚える
    <div
      onFocus={rememberFocus}
      className="flex h-full flex-col text-sm/relaxed"
    >
      <div
        ref={listRef}
        role="log"
        aria-label="質問と答え"
        // biome-ignore lint/a11y/noNoninteractiveTabindex: キーボードで選んで、矢印キーで読み進める
        tabIndex={0}
        aria-busy={isAnswering}
        className="grid min-h-0 flex-1 content-start gap-6 overflow-y-auto overscroll-contain px-4 pb-4 -outline-offset-2 [overflow-anchor:none] empty:pb-0"
      >
        {earlier.isFailed && (
          <div className="grid gap-2">
            <p role="alert" className="text-alert">
              前の会話を読み込めませんでした。
            </p>
            <button
              type="button"
              onClick={earlier.load}
              className="justify-self-start rounded-lg bg-field px-3.5 py-2"
            >
              もう一度読み込む
            </button>
          </div>
        )}
        {earlier.hasMore && !earlier.isFailed && (
          // 読み込むたびに作り直して、まだ見えていれば、続けて読む
          <LoadEarlier
            key={earlier.pageCount}
            listRef={listRef}
            onShown={earlier.load}
          />
        )}
        {exchanges.map((exchange) => (
          <div key={exchange.id} className="grid gap-4">
            <div className="grid justify-items-end gap-2">
              {exchange.question && (
                <Question askedAt={exchange.askedAt}>
                  {exchange.question}
                </Question>
              )}
              {exchange.places.length > 0 && (
                <CircledPlaces places={exchange.places} />
              )}
            </div>
            <Answer
              exchange={exchange}
              isLatest={exchange === exchanges.at(-1)}
              onStop={stop}
              onAskAgain={askAgain}
              onInquire={() => {
                if (exchange.question) onInquire(exchange.question);
              }}
              onVisitObject={onVisitObject}
              onOpenPage={onOpenPage}
            />
          </div>
        ))}
      </div>
      {/* 台の左右と下の線は、横にはみ出した分を切って隠す */}
      <div className="grid min-h-0 gap-3 overflow-x-hidden overflow-y-auto pt-2">
        {!earlier.isPending && exchanges.length === 0 && (
          <div className="px-4">
            <Examples onAsk={ask} />
          </div>
        )}
        <ComposerTray>
          <QuestionForm isAnswering={isAnswering} onAsk={ask} />
        </ComposerTray>
      </div>
    </div>
  );
}

interface LoadEarlierProps {
  listRef: RefObject<HTMLElement | null>;
  onShown: () => void;
}

/** 一覧の一番上。ここまで送ると、前の分を読み込む。 */
function LoadEarlier({ listRef, onShown }: LoadEarlierProps) {
  const ref = useRef<HTMLParagraphElement>(null);
  const onShownRef = useRef(onShown);
  onShownRef.current = onShown;
  useEffect(() => {
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) onShownRef.current();
      },
      { root: listRef.current },
    );
    if (ref.current) observer.observe(ref.current);
    return () => observer.disconnect();
  }, [listRef]);
  return (
    <p ref={ref} className="text-center text-foreground/70 text-xs">
      読み込んでいます
    </p>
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
