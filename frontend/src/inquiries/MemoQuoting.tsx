import { X } from "lucide-react";
import { type ReactNode, useState } from "react";
import type { MemoDetail } from "../api";
import { ComposerTray } from "../composer-tray/ComposerTray";
import { nameMemo } from "../memos/memo-name";
import { useMemos } from "../memos/use-memos";
import { MemoThumbnail } from "./Attachments";
import {
  InquiryForm,
  type MessageDraft,
  type PassedQuestion,
} from "./InquiryForm";
import { MemoPicker } from "./MemoPicker";
import type { QuotingDraft } from "./use-own-inquiry";

// API でも、同じ数で断る（backend/app/inquiries/attachments.py）
const MAX_MEMOS = 5;

interface MemoQuotingProps {
  propertyId: number;
  /** 入力欄の名前 */
  label: string;
  /** ボタンの名前 */
  action: string;
  onSend: (draft: QuotingDraft) => Promise<unknown>;
  passedQuestion?: PassedQuestion;
}

/** 内見している人が、この物件に残したメモを選んで、問い合わせに引用する。 */
export function MemoQuoting({
  propertyId,
  label,
  action,
  onSend,
  passedQuestion,
}: MemoQuotingProps) {
  const { memos } = useMemos(propertyId);
  const [chosenIds, setChosenIds] = useState<number[]>([]);
  const [isPicking, setIsPicking] = useState(false);
  // 書いた人が消したメモは、引用しない
  const quoted = chosenIds.flatMap((id) =>
    memos.filter((memo) => memo.id === id),
  );

  async function send(draft: MessageDraft) {
    await onSend({ ...draft, memoIds: quoted.map(({ id }) => id) });
    setChosenIds([]);
  }

  let quotes: ReactNode;
  if (quoted.length > 0) {
    quotes = quoted.map((memo) => (
      <QuotedChip
        key={memo.id}
        memo={memo}
        onRemove={() =>
          setChosenIds(chosenIds.filter((other) => other !== memo.id))
        }
      />
    ));
  }
  // メモが無ければ、添えるボタンで、すぐにファイルを選ぶ
  let addMemo: (() => void) | undefined;
  if (memos.length > 0) addMemo = () => setIsPicking(true);

  return (
    <ComposerTray>
      <InquiryForm
        label={label}
        action={action}
        onSend={send}
        quotes={quotes}
        onAddMemo={addMemo}
        passedQuestion={passedQuestion}
      />
      {isPicking && (
        <MemoPicker
          memos={memos}
          chosenIds={quoted.map(({ id }) => id)}
          limit={MAX_MEMOS}
          onChoose={setChosenIds}
          onClose={() => setIsPicking(false)}
        />
      )}
    </ComposerTray>
  );
}

interface QuotedChipProps {
  memo: MemoDetail;
  onRemove: () => void;
}

/** 入力欄の上に並べる、引用するメモ。 */
function QuotedChip({ memo, onRemove }: QuotedChipProps) {
  const name = nameMemo(memo.object);
  return (
    <li className="flex max-w-full items-center gap-2 rounded-lg bg-field pl-1 text-sm">
      <MemoThumbnail memoId={memo.id} className="aspect-4/3 h-8 rounded" />
      <span className="truncate">{name}</span>
      <button
        type="button"
        aria-label={`${name}の引用をやめる`}
        title="引用をやめる"
        onClick={onRemove}
        className="grid size-9 shrink-0 place-items-center rounded-lg hover:bg-foreground/10"
      >
        <X aria-hidden="true" className="size-4" />
      </button>
    </li>
  );
}
