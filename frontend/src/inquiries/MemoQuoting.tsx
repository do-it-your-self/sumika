import {
  type Announcements,
  DndContext,
  type DragEndEvent,
  DragOverlay,
  KeyboardSensor,
  MouseSensor,
  TouchSensor,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import { X } from "lucide-react";
import { type ReactNode, useState } from "react";
import { createPortal } from "react-dom";
import type { MemoDetail } from "../api";
import { ComposerTray } from "../composer-tray/ComposerTray";
import { nameMemo } from "../memos/memo-name";
import { useMemos } from "../memos/use-memos";
import { MemoThumbnail } from "./Attachments";
import { InquiryForm, type MessageDraft } from "./InquiryForm";
import type { QuotingDraft } from "./use-own-inquiry";

// API でも、同じ数で断る（backend/app/inquiries/attachments.py）
const MAX_MEMOS = 5;
const FORM_ID = "inquiry-form";

interface MemoQuotingProps {
  propertyId: number;
  /** 入力欄の名前 */
  label: string;
  /** ボタンの名前 */
  action: string;
  onSend: (draft: QuotingDraft) => Promise<unknown>;
}

/** 内見している人が、この物件に残したメモを、入力欄へドラッグして引用する。 */
export function MemoQuoting({
  propertyId,
  label,
  action,
  onSend,
}: MemoQuotingProps) {
  const { memos } = useMemos(propertyId);
  const [chosenIds, setChosenIds] = useState<number[]>([]);
  const [draggedId, setDraggedId] = useState<number>();
  // 書いた人が消したメモは、引用しない
  const quoted = chosenIds.flatMap((id) =>
    memos.filter((memo) => memo.id === id),
  );
  const isFull = quoted.length >= MAX_MEMOS;
  const dragged = memos.find(({ id }) => id === draggedId);
  const sensors = useSensors(
    // 少し動かしてから運び始めるので、押しただけでは何も起きない
    useSensor(MouseSensor, { activationConstraint: { distance: 4 } }),
    // 指では、長押ししてから運ぶ。すぐに動かすと、一覧を横に送れる
    useSensor(TouchSensor, {
      activationConstraint: { delay: 200, tolerance: 8 },
    }),
    useSensor(KeyboardSensor),
  );

  function nameOf(id: string | number) {
    return nameMemo(
      memos.find((memo) => memo.id === Number(id))?.object ?? null,
    );
  }

  const announcements: Announcements = {
    onDragStart: ({ active }) =>
      `${nameOf(active.id)}を持ち上げました。入力欄へ運んでください`,
    onDragOver: ({ over }) => {
      if (over) return "入力欄の上です。離すと引用します";
      return "入力欄の外です";
    },
    onDragEnd: ({ active, over }) => {
      if (over) return `${nameOf(active.id)}を引用しました`;
      return "引用をやめました";
    },
    onDragCancel: () => "引用をやめました",
  };

  function drop({ active, over }: DragEndEvent) {
    setDraggedId(undefined);
    if (over?.id !== FORM_ID) return;
    const id = Number(active.id);
    if (chosenIds.includes(id) || isFull) return;
    setChosenIds([...chosenIds, id]);
  }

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

  return (
    <DndContext
      sensors={sensors}
      accessibility={{
        announcements,
        screenReaderInstructions: {
          draggable:
            "スペースキーで持ち上げ、矢印キーで入力欄へ運び、もう一度スペースキーで引用します。Esc でやめます",
        },
      }}
      onDragStart={({ active }) => setDraggedId(Number(active.id))}
      onDragEnd={drop}
      onDragCancel={() => setDraggedId(undefined)}
    >
      {/* メモの一覧と入力欄は、上の角が丸い台に一緒に載せる */}
      <ComposerTray className="grid gap-2">
        {memos.length > 0 && (
          <div className="grid gap-1">
            {/* 引用できる数に達したときだけ、それ以上ドラッグしても引用できない理由を出す */}
            {isFull && (
              <p className="text-foreground/70 text-xs">
                メモは、1 回に {MAX_MEMOS} つまで引用できます
              </p>
            )}
            <ul
              aria-label="この物件のメモ"
              className="flex gap-2 overflow-x-auto pb-1"
            >
              {memos.map((memo) => (
                <li key={memo.id} className="shrink-0">
                  <DraggableMemo
                    memo={memo}
                    isDisabled={isFull || chosenIds.includes(memo.id)}
                  />
                </li>
              ))}
            </ul>
          </div>
        )}
        <DropForm label={label} action={action} onSend={send} quotes={quotes} />
      </ComposerTray>
      {createPortal(
        <DragOverlay dropAnimation={null}>
          {dragged && (
            <MemoThumbnail
              memoId={dragged.id}
              className="aspect-4/3 w-20 cursor-grabbing rounded-lg shadow-md"
            />
          )}
        </DragOverlay>,
        document.body,
      )}
    </DndContext>
  );
}

interface DraggableMemoProps {
  memo: MemoDetail;
  /** 引用したか、もう引用できない */
  isDisabled: boolean;
}

function DraggableMemo({ memo, isDisabled }: DraggableMemoProps) {
  const name = nameMemo(memo.object);
  const { attributes, listeners, setNodeRef, isDragging } = useDraggable({
    id: memo.id,
    disabled: isDisabled,
  });
  return (
    <button
      ref={setNodeRef}
      type="button"
      aria-label={`${name}を引用する`}
      title={name}
      data-faded={isDisabled || isDragging}
      {...attributes}
      {...listeners}
      className="block cursor-grab overflow-hidden rounded-lg border border-line data-[faded=true]:cursor-default data-[faded=true]:opacity-40"
    >
      <MemoThumbnail memoId={memo.id} className="aspect-4/3 w-20" />
    </button>
  );
}

interface DropFormProps {
  label: string;
  action: string;
  onSend: (draft: MessageDraft) => Promise<unknown>;
  quotes: ReactNode;
}

/** メモを落とせる入力欄。 */
function DropForm(props: DropFormProps) {
  const { setNodeRef, isOver } = useDroppable({ id: FORM_ID });
  return <InquiryForm {...props} dropRef={setNodeRef} isDropTarget={isOver} />;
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
