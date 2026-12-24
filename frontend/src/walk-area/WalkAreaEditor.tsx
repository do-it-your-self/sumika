import { type PointerEvent, useRef, useState } from "react";
import type { WalkArea } from "../api";
import type { FetchFile } from "../house-viewer/download";
import { LoadFailure } from "../house-viewer/LoadFailure";
import { LoadProgress } from "../house-viewer/LoadProgress";
import { ChoiceButtons } from "../overhead-map/ChoiceButtons";
import { DraftLine } from "../overhead-map/Corners";
import {
  distanceBetween,
  type FloorPoint,
} from "../overhead-map/floor-outline";
import { nameFloor } from "../overhead-map/name-floor";
import { locateOnMap, OverheadMap } from "../overhead-map/OverheadMap";
import { useFloorPictures } from "../overhead-map/use-floor-pictures";
import { DrawnArea } from "./DrawnArea";
import {
  type Corner,
  type Drawing,
  findCorner,
  findProblem,
  findShape,
  moveCorner,
  removeShape,
  type Shape,
  startDrawing,
} from "./drawing";

/** 角を押したとみなす広さ（画面の px）。指でも押せる大きさにする */
const CORNER_REACH = 16;
/** 階段で通れる幅（メートル）。目が壁に近づきすぎると 3DGS が崩れるので、階段そのものより狭くする */
const STAIRS_WIDTH = 0.5;
/** 向きを決めたとみなす、動かした長さ（メートル） */
const TURN_REACH = 0.2;

const TOOLS = {
  floors: "範囲を囲む",
  stairs: "階段をなぞる",
  start: "立つ位置を置く",
  edit: "選んで直す",
};
type Tool = keyof typeof TOOLS;

const HINTS: Record<Tool, string> = {
  floors: "角を順に押し、最初の角をもう一度押すと、囲み終わります",
  stairs: "階段の真ん中を、下の端から上の端まで、曲がる所も順に押します",
  start: "立つ所を押したまま、見る向きへ動かします",
  edit: "丸を動かすと、形が変わります。範囲や階段を押すと、消せます",
};

interface WalkAreaEditorProps {
  fetchSplat: FetchFile;
  floorHeights: number[];
  saved: WalkArea | null;
  isSaving: boolean;
  /** 保存できなかった理由か、保存したことの知らせ */
  notice: string | null;
  onSave: (area: WalkArea) => void;
  /** 描いたものが変わった */
  onChange: () => void;
}

/** 上から見た家の図の上に、歩ける範囲、階段、最初に立つ位置を描く。 */
export default function WalkAreaEditor({
  fetchSplat,
  floorHeights,
  saved,
  isSaving,
  notice,
  onSave,
  onChange,
}: WalkAreaEditorProps) {
  const map = useFloorPictures(fetchSplat, floorHeights);
  const [drawing, setDrawing] = useState(() => startDrawing(saved));
  const [floorHeight, setFloorHeight] = useState(floorHeights[0]);
  const [tool, setTool] = useState<Tool>(() => {
    if (saved) return "edit";
    return "floors";
  });
  /** 描いている途中の角と、描き始めた階 */
  const [draft, setDraft] = useState<FloorPoint[]>([]);
  const [draftFloor, setDraftFloor] = useState(floorHeight);
  const [selected, setSelected] = useState<Shape | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  /** 押している間に動かしている角 */
  const movingRef = useRef<Corner | null>(null);

  function change(next: Drawing) {
    setDrawing(next);
    setProblem(null);
    onChange();
  }

  function chooseTool(next: Tool) {
    setTool(next);
    setDraft([]);
    setSelected(null);
  }

  function chooseFloor(next: number) {
    setFloorHeight(next);
    setSelected(null);
    // 階段は、階の図を切り替えながら、続けてなぞれる
    if (tool === "floors") setDraft([]);
  }

  function addCorner(point: FloorPoint) {
    if (draft.length === 0) setDraftFloor(floorHeight);
    setDraft([...draft, point]);
  }

  function finishFloor() {
    const floor = { floor_height_m: floorHeight, outline: draft };
    change({ ...drawing, floors: [...drawing.floors, floor] });
    setDraft([]);
  }

  const upperFloor = floorHeights[floorHeights.indexOf(draftFloor) + 1];
  function finishStairs() {
    const stairs = {
      lower_floor_height_m: draftFloor,
      upper_floor_height_m: upperFloor,
      path: draft,
      width_m: STAIRS_WIDTH,
    };
    change({ ...drawing, stairs: [...drawing.stairs, stairs] });
    setDraft([]);
  }

  function press(event: PointerEvent<SVGSVGElement>) {
    if (event.button !== 0 || isSaving) return;
    const point = locateOnMap(event);
    const pixelsPerMeter = event.currentTarget.getScreenCTM()?.a ?? 1;
    const reach = CORNER_REACH / pixelsPerMeter;
    event.currentTarget.setPointerCapture(event.pointerId);

    if (tool === "floors") {
      const closes =
        draft.length > 0 && distanceBetween(draft[0], point) <= reach;
      if (!closes) addCorner(point);
      else if (draft.length >= 3) finishFloor();
    }
    if (tool === "stairs") addCorner(point);
    if (tool === "start") {
      const [x, z] = point;
      const yaw = drawing.start?.yaw ?? 0;
      change({ ...drawing, start: { floor_height_m: floorHeight, x, z, yaw } });
    }
    if (tool === "edit") {
      const corner = findCorner(drawing, floorHeight, point, reach);
      movingRef.current = corner;
      setSelected(corner ?? findShape(drawing, floorHeight, point));
    }
  }

  function move(event: PointerEvent<SVGSVGElement>) {
    if (!event.currentTarget.hasPointerCapture(event.pointerId)) return;
    const point = locateOnMap(event);
    if (movingRef.current) {
      change(moveCorner(drawing, movingRef.current, point));
    }
    if (tool === "start" && drawing.start) {
      const { x, z } = drawing.start;
      if (distanceBetween([x, z], point) < TURN_REACH) return;
      const yaw = Math.atan2(x - point[0], z - point[1]);
      change({ ...drawing, start: { ...drawing.start, yaw } });
    }
  }

  function save() {
    const { floors, stairs, start } = drawing;
    let found = findProblem(drawing, floorHeights);
    if (draft.length > 0) found = "描いている途中のものを、描き終えてください";
    setProblem(found);
    if (!found && start) onSave({ floors, stairs, start });
  }

  const picture =
    map.status === "ready" &&
    map.pictures.find((row) => row.floorHeight === floorHeight);
  const canDrawStairs = draft.length > 0 || floorHeight !== floorHeights.at(-1);
  let hint = HINTS[tool];
  if (tool === "stairs" && !canDrawStairs) {
    hint = "階段は、下の階の図から描き始めます";
  }

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center gap-x-8 gap-y-3">
        <ChoiceButtons
          label="階"
          choices={floorHeights.map((height) => ({
            value: height,
            name: nameFloor(floorHeights, height),
          }))}
          chosen={floorHeight}
          onChoose={chooseFloor}
        />
        <ChoiceButtons
          label="描くもの"
          choices={(Object.keys(TOOLS) as Tool[])
            .filter((name) => name !== "stairs" || floorHeights.length > 1)
            .map((name) => ({ value: name, name: TOOLS[name] }))}
          chosen={tool}
          onChoose={chooseTool}
        />
      </div>
      <div className="flex min-h-10 flex-wrap items-center gap-x-4 gap-y-2">
        <p className="text-sm text-white/70">{hint}</p>
        {draft.length > 0 && (
          <SmallButton onClick={() => setDraft(draft.slice(0, -1))}>
            1 つ戻す
          </SmallButton>
        )}
        {tool === "stairs" && draft.length >= 2 && (
          <SmallButton onClick={finishStairs}>なぞり終える</SmallButton>
        )}
        {selected?.kind === "stairs" && (
          <label className="flex items-center gap-3 text-sm">
            通れる幅
            <input
              type="range"
              min={0.3}
              max={1.5}
              step={0.1}
              value={drawing.stairs[selected.index].width_m}
              onChange={({ target }) => {
                const stairs = {
                  ...drawing.stairs[selected.index],
                  width_m: target.valueAsNumber,
                };
                change({
                  ...drawing,
                  stairs: drawing.stairs.with(selected.index, stairs),
                });
              }}
              className="accent-accent"
            />
          </label>
        )}
        {selected && (
          <SmallButton
            onClick={() => {
              change(removeShape(drawing, selected));
              setSelected(null);
            }}
          >
            消す
          </SmallButton>
        )}
      </div>
      <div className="relative h-[calc(100dvh-24rem)] min-h-80 overflow-hidden rounded-lg bg-panel">
        {map.status === "loading" && <LoadProgress percent={map.percent} />}
        {map.status === "failed" && <LoadFailure />}
        {picture && (
          <OverheadMap
            picture={picture}
            aria-label={`上から見た ${nameFloor(floorHeights, floorHeight)}`}
            role="img"
            onPointerDown={press}
            onPointerMove={move}
            onPointerUp={() => {
              movingRef.current = null;
            }}
          >
            <DrawnArea
              drawing={drawing}
              floorHeight={floorHeight}
              selected={selected}
            />
            <DraftLine corners={draft} />
          </OverheadMap>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-4">
        <button
          type="button"
          disabled={isSaving || map.status !== "ready"}
          onClick={save}
          className="rounded-lg bg-accent px-5 py-3 font-bold text-background disabled:opacity-50"
        >
          歩ける範囲を保存する
        </button>
        <p role="status">{problem ?? notice}</p>
      </div>
    </div>
  );
}

function SmallButton({
  onClick,
  children,
}: {
  onClick: () => void;
  children: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="rounded-lg bg-field px-4 py-2 text-sm"
    >
      {children}
    </button>
  );
}
