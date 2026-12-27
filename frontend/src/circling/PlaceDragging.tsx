import {
  type Active,
  DndContext,
  DragOverlay,
  PointerSensor,
  pointerWithin,
  useDndContext,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import { snapCenterToCursor } from "@dnd-kit/modifiers";
import type { ReactNode } from "react";
import type { CircledPlace } from "../api";
import { namePlace } from "./place-name";

/** これより動かすまでは、押しただけとみなす（px） */
const DRAG_DISTANCE = 8;

interface PlaceDraggingProps {
  /** 囲んだ所を、チャットに置いたとき */
  onDrop: (place: CircledPlace) => void;
  children: ReactNode;
}

/** 囲んだ所をつかんで、チャットへ運べる範囲。つかむ所と置く所の両方を囲む。 */
export function PlaceDragging({ onDrop, children }: PlaceDraggingProps) {
  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: { distance: DRAG_DISTANCE },
    }),
  );
  return (
    <DndContext
      sensors={sensors}
      collisionDetection={pointerWithin}
      // 画面の端へ運んでも、画面ごと動かさない
      autoScroll={false}
      accessibility={{ announcements: ANNOUNCEMENTS }}
      onDragEnd={({ active, over }) => {
        if (over) onDrop(placeOf(active));
      }}
    >
      {children}
      <DragOverlay
        dropAnimation={null}
        modifiers={[snapCenterToCursor]}
        className="grid place-items-center text-sm"
      >
        <DraggedTag />
      </DragOverlay>
    </DndContext>
  );
}

/** 運んでいる間の札。指に隠れないように、指より上に出す。 */
function DraggedTag() {
  const { active } = useDndContext();
  if (!active) return null;
  return (
    <span className="-translate-y-[150%] cursor-grabbing whitespace-nowrap rounded-md bg-accent px-3 text-background leading-8 shadow-md">
      {namePlace(placeOf(active))}
    </span>
  );
}

function placeOf(active: Active): CircledPlace {
  return active.data.current?.place;
}

const ANNOUNCEMENTS = {
  onDragStart: ({ active }: { active: Active }) =>
    `${namePlace(placeOf(active))}をつかみました`,
  onDragOver: () => undefined,
  onDragEnd: ({ active, over }: { active: Active; over: unknown }) => {
    if (over) return `${namePlace(placeOf(active))}を質問に付けました`;
  },
  onDragCancel: () => undefined,
};
