import { useDraggable } from "@dnd-kit/core";
import { X } from "lucide-react";
import type { Ref } from "react";
import type { CircledPlace } from "../api";
import { toPath } from "../handwriting/strokes";
import { namePlace } from "./place-name";
import { tagPosition } from "./tag-position";

/** 線の外側でも、これだけ近ければ、囲みを押したとみなす。画面の高さが 1 */
const TOUCH_MARGIN = 0.02;

interface PlaceActionsProps {
  places: CircledPlace[];
  /** 質問かメモかを選んでいる所 */
  chosen: CircledPlace | null;
  onChoose: (place: CircledPlace | null) => void;
  onAsk: (place: CircledPlace) => void;
  onWriteMemo: (place: CircledPlace) => void;
  onRemove: (place: CircledPlace) => void;
}

/** 囲んだ所の中と札。押すと、質問かメモかを選べ、チャットまで動かすと、質問に引用する。 */
export function PlaceActions({
  places,
  chosen,
  onChoose,
  ...actions
}: PlaceActionsProps) {
  function toggle(place: CircledPlace) {
    if (place === chosen) onChoose(null);
    else onChoose(place);
  }

  return (
    <div className="@container-size pointer-events-none absolute inset-0 touch-none overflow-hidden text-sm">
      <svg
        aria-hidden="true"
        viewBox="-0.5 -0.5 1 1"
        className="absolute left-1/2 h-full -translate-x-1/2 overflow-visible"
      >
        {places.map((place, index) => (
          <PlaceArea
            // biome-ignore lint/suspicious/noArrayIndexKey: 中に状態を持たない
            key={index}
            id={`area-${index}`}
            place={place}
            onPress={() => toggle(place)}
          />
        ))}
      </svg>
      <ul>
        {places.map((place, index) => (
          <PlaceTag
            // biome-ignore lint/suspicious/noArrayIndexKey: 中に状態を持たない
            key={index}
            id={`tag-${index}`}
            place={place}
            isChosen={place === chosen}
            onPress={() => toggle(place)}
            {...actions}
          />
        ))}
      </ul>
    </div>
  );
}

interface PlaceAreaProps {
  id: string;
  place: CircledPlace;
  onPress: () => void;
}

/** 囲んだ線の内側。目には見えない。 */
function PlaceArea({ id, place, onPress }: PlaceAreaProps) {
  const { setNodeRef, listeners } = useDraggable({ id, data: { place } });
  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: キーボードでは、札のボタンを押す
    <path
      // 型は HTML の要素だけだが、大きさを測るだけなので、SVG でもよい
      ref={setNodeRef as Ref<unknown> as Ref<SVGPathElement>}
      {...listeners}
      onClick={onPress}
      d={toPath([place.line])}
      fill="transparent"
      stroke="transparent"
      strokeWidth={TOUCH_MARGIN * 2}
      className="pointer-events-auto cursor-grab touch-none"
    />
  );
}

interface PlaceTagProps
  extends Pick<PlaceActionsProps, "onAsk" | "onWriteMemo" | "onRemove"> {
  id: string;
  place: CircledPlace;
  isChosen: boolean;
  onPress: () => void;
}

function PlaceTag({
  id,
  place,
  isChosen,
  onPress,
  onAsk,
  onWriteMemo,
  onRemove,
}: PlaceTagProps) {
  const { setNodeRef, listeners } = useDraggable({ id, data: { place } });
  const name = namePlace(place);
  return (
    <li
      data-chosen={isChosen || undefined}
      // 下に出る案内の文より手前に出す
      className="pointer-events-auto absolute z-1 whitespace-nowrap rounded-md bg-panel shadow-md data-chosen:z-2"
      // 左上の道具に重ねると、押せなくなる
      style={{ translate: tagPosition(place.line, "10rem") }}
    >
      <div className="flex">
        <button
          ref={setNodeRef}
          type="button"
          aria-expanded={isChosen}
          {...listeners}
          onClick={onPress}
          className="min-h-8 flex-1 cursor-grab touch-none rounded-md px-2 text-left hover:bg-foreground/10 pointer-coarse:min-h-11"
        >
          {name}
        </button>
        <button
          type="button"
          aria-label={`${name}の囲みを消す`}
          onClick={() => onRemove(place)}
          className="grid size-8 place-items-center rounded-md hover:bg-foreground/10 pointer-coarse:size-11"
        >
          <X aria-hidden="true" className="size-4" />
        </button>
      </div>
      {isChosen && (
        <div className="flex gap-1 p-1 pt-0">
          <ActionButton name="AI に質問" onClick={() => onAsk(place)} />
          <ActionButton name="メモを残す" onClick={() => onWriteMemo(place)} />
        </div>
      )}
    </li>
  );
}

function ActionButton({
  name,
  onClick,
}: {
  name: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="rounded-md bg-field px-3 leading-8 hover:bg-foreground/20 pointer-coarse:leading-11"
    >
      {name}
    </button>
  );
}
