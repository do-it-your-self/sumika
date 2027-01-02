import {
  BookOpen,
  Eye,
  FileText,
  Map as MapIcon,
  MapPin,
  Ruler,
} from "lucide-react";
import { useState } from "react";
import type { DocumentPage } from "../api";
import { type BasisLabel, isFromHouseData, labelBases } from "./basis-label";
import type { Exchange, FailureReason, Paragraph } from "./conversation";
import { ObjectButtons } from "./ObjectButtons";
import { objectsOf } from "./objects-in-answer";
import { SentTime } from "./SentTime";

interface AnswerProps {
  exchange: Exchange;
  /** 送り直せるのは、最後の質問だけ */
  isLatest: boolean;
  onStop: () => void;
  onAskAgain: () => void;
  /** 質問の文を、担当者への問い合わせにする */
  onInquire: () => void;
  onVisitObject: (objectId: number) => void;
  onOpenPage: (page: DocumentPage) => void;
}

/** 質問への答え。段落ごとに、何を根拠にしたかを札で示す。 */
export function Answer({
  exchange,
  isLatest,
  onStop,
  onAskAgain,
  onInquire,
  onVisitObject,
  onOpenPage,
}: AnswerProps) {
  const { paragraphs, answeredAt, progress } = exchange;
  const isAnswering = progress.type === "answering";
  // 一般の知識や画面の絵だけの答えには、札を付けない
  const hasLabels = paragraphs.some(({ bases }) => bases.some(isFromHouseData));

  return (
    <div className="grid gap-4">
      {paragraphs.length > 0 && (
        <div className="grid gap-1">
          {answeredAt && <SentTime time={answeredAt} />}
          <div className="grid gap-4">
            {paragraphs.map((paragraph) => (
              <AnswerParagraph
                key={paragraph.number}
                paragraph={paragraph}
                hasLabels={hasLabels}
                isWriting={isAnswering && paragraph === paragraphs.at(-1)}
                onVisitObject={onVisitObject}
                onOpenPage={onOpenPage}
              />
            ))}
          </div>
        </div>
      )}
      {isAnswering && paragraphs.length === 0 && <Waiting />}
      {isAnswering && <AnswerButton onClick={onStop}>止める</AnswerButton>}
      {progress.type === "failed" && (
        <Failure
          reason={progress.reason}
          isLatest={isLatest}
          onAskAgain={onAskAgain}
        />
      )}
      {progress.type === "answered" && progress.suggestsInquiry && isLatest && (
        <InquirySuggestion onInquire={onInquire} />
      )}
      {progress.type === "stopped" && (
        <div className="grid gap-2">
          <p>答えを止めました。</p>
          {isLatest && <AskAgainButton onAskAgain={onAskAgain} />}
        </div>
      )}
    </div>
  );
}

/** 担当者への問い合わせを勧める表示。 */
function InquirySuggestion({ onInquire }: { onInquire: () => void }) {
  const [isDeclined, setIsDeclined] = useState(false);
  if (isDeclined) return null;
  return (
    <div className="grid gap-2">
      <p>質問の内容をそのまま問い合わせますか？</p>
      <div className="flex flex-wrap gap-2">
        <AnswerButton onClick={() => setIsDeclined(true)}>
          問い合わせない
        </AnswerButton>
        <AnswerButton onClick={onInquire}>問い合わせる</AnswerButton>
      </div>
    </div>
  );
}

interface AnswerParagraphProps {
  paragraph: Paragraph;
  hasLabels: boolean;
  isWriting: boolean;
  onVisitObject: (objectId: number) => void;
  onOpenPage: (page: DocumentPage) => void;
}

function AnswerParagraph({
  paragraph,
  hasLabels,
  isWriting,
  onVisitObject,
  onOpenPage,
}: AnswerParagraphProps) {
  const labels = labelBases(paragraph.bases);
  return (
    <div className="grid gap-2">
      <p className="wrap-anywhere whitespace-pre-wrap">{paragraph.text}</p>
      {/* 書いている途中で出すと、読んでいる文が動く */}
      {!isWriting && (
        <ObjectButtons
          objects={objectsOf(paragraph.bases)}
          onVisit={onVisitObject}
        />
      )}
      {!isWriting && hasLabels && labels.length > 0 && (
        <ul className="flex flex-wrap gap-1.5">
          {labels.map((label) => (
            <Basis key={keyOf(label)} label={label} onOpenPage={onOpenPage} />
          ))}
        </ul>
      )}
    </div>
  );
}

const BASIS_ICONS = {
  document: FileText,
  fact: Ruler,
  relation: MapPin,
  room: MapIcon,
  screen: Eye,
  general_knowledge: BookOpen,
};

/** 同じ資料に添えた画像は、札の言葉が同じになる。 */
function keyOf({ text, page }: BasisLabel) {
  if (page) return page.page_id;
  return text;
}

interface BasisProps {
  label: BasisLabel;
  onOpenPage: (page: DocumentPage) => void;
}

function Basis({ label, onOpenPage }: BasisProps) {
  const Icon = BASIS_ICONS[label.type];
  const { page } = label;
  if (page) {
    return (
      <li>
        <button
          type="button"
          onClick={() => onOpenPage(page)}
          className="flex gap-1.5 rounded-md bg-field px-2 py-1 text-left text-accent text-xs"
        >
          <Icon aria-hidden="true" className="size-4 shrink-0" />
          {label.text}
        </button>
      </li>
    );
  }
  return (
    <li className="flex gap-1.5 rounded-md bg-field px-2 py-1 text-foreground/80 text-xs">
      <Icon aria-hidden="true" className="size-4 shrink-0" />
      {label.text}
    </li>
  );
}

/** 答えの最初の文が届くまでの表示。 */
function Waiting() {
  return (
    <div className="grid w-fit gap-2">
      <p>答えを考えています</p>
      <div className="h-1 overflow-hidden rounded-full bg-field">
        <div className="h-full w-1/3 animate-sweep rounded-full bg-accent" />
      </div>
    </div>
  );
}

const NOT_CREATED =
  "回答が作成できませんでした。\n通信状況の確認や、ブラウザの設定を確認してください。";

const FAILURES: Record<FailureReason, string> = {
  busy: NOT_CREATED,
  unavailable: NOT_CREATED,
  refused: "この質問には答えられません。",
  too_long: "答えが長くなりすぎたので、途中で止まりました。",
};

interface FailureProps {
  reason: FailureReason;
  isLatest: boolean;
  onAskAgain: () => void;
}

function Failure({ reason, isLatest, onAskAgain }: FailureProps) {
  return (
    <div className="grid gap-2">
      <p role="alert" className="whitespace-pre-line text-alert">
        {FAILURES[reason]}
      </p>
      {reason === "busy" && isLatest && (
        <AskAgainButton onAskAgain={onAskAgain} />
      )}
    </div>
  );
}

function AskAgainButton({ onAskAgain }: { onAskAgain: () => void }) {
  return <AnswerButton onClick={onAskAgain}>もう一度質問する</AnswerButton>;
}

interface AnswerButtonProps {
  onClick: () => void;
  children: string;
}

function AnswerButton({ onClick, children }: AnswerButtonProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="justify-self-start rounded-lg bg-field px-3.5 py-2"
    >
      {children}
    </button>
  );
}
