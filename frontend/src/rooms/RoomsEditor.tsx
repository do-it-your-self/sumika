import { type PointerEvent, type ReactNode, useRef, useState } from "react";
import type { RoomShape } from "../api";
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
import {
  cornerReach,
  locateOnMap,
  OverheadMap,
} from "../overhead-map/OverheadMap";
import { SmallButton } from "../overhead-map/SmallButton";
import { useFloorPictures } from "../overhead-map/use-floor-pictures";
import { DrawnRooms } from "./DrawnRooms";
import {
  alignToRooms,
  findCorner,
  findRoomAt,
  moveCorner,
  type RoomCorner,
} from "./room-drawing";

const TOOLS = { draw: "部屋を囲む", edit: "選んで直す" };
type Tool = keyof typeof TOOLS;

const HINTS: Record<Tool, string> = {
  draw: "部屋の角を順に押し、最初の角をもう一度押すと、囲み終わります",
  edit: "丸を動かすと、形が変わります。部屋を押すと、名前を変えたり、消したりできます",
};

interface RoomsEditorProps {
  fetchSplat: FetchFile;
  floorHeights: number[];
  saved: RoomShape[];
  /** その階の部屋の下に敷くもの */
  underlay: (floorHeight: number) => ReactNode;
  isSaving: boolean;
  /** 保存できなかった理由か、保存したことの知らせ */
  notice: string | null;
  onSave: (rooms: RoomShape[]) => void;
  /** 描いたものが変わった */
  onChange: () => void;
}

/** 上から見た家の図の上で、部屋を囲み、名前を付ける。 */
export default function RoomsEditor({
  fetchSplat,
  floorHeights,
  saved,
  underlay,
  isSaving,
  notice,
  onSave,
  onChange,
}: RoomsEditorProps) {
  const map = useFloorPictures(fetchSplat, floorHeights);
  const [rooms, setRooms] = useState(saved);
  const [floorHeight, setFloorHeight] = useState(floorHeights[0]);
  const [tool, setTool] = useState<Tool>(() => {
    if (saved.length > 0) return "edit";
    return "draw";
  });
  /** 囲んでいる途中の角 */
  const [draft, setDraft] = useState<FloorPoint[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  /** 押している間に動かしている角 */
  const movingRef = useRef<RoomCorner | null>(null);

  function change(next: RoomShape[]) {
    setRooms(next);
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
    setDraft([]);
    setSelected(null);
  }

  /** 囲み終えた部屋を選び、続けて名前を書けるようにする。 */
  function finishRoom() {
    const room = { name: "", floor_height_m: floorHeight, outline: draft };
    change([...rooms, room]);
    setDraft([]);
    setSelected(rooms.length);
  }

  function press(event: PointerEvent<SVGSVGElement>) {
    if (event.button !== 0 || isSaving) return;
    const point = locateOnMap(event);
    const reach = cornerReach(event);
    event.currentTarget.setPointerCapture(event.pointerId);

    if (tool === "edit") {
      const corner = findCorner(rooms, floorHeight, point, reach);
      movingRef.current = corner;
      setSelected(corner?.room ?? findRoomAt(rooms, floorHeight, point));
      return;
    }
    setSelected(null);
    const closes =
      draft.length > 0 && distanceBetween(draft[0], point) <= reach;
    if (!closes) {
      setDraft([...draft, alignToRooms(rooms, floorHeight, point, reach)]);
    } else if (draft.length >= 3) finishRoom();
  }

  function move(event: PointerEvent<SVGSVGElement>) {
    const moving = movingRef.current;
    if (!moving || isSaving) return;
    const to = alignToRooms(
      rooms,
      floorHeight,
      locateOnMap(event),
      cornerReach(event),
      moving,
    );
    change(moveCorner(rooms, moving, to));
  }

  function save() {
    if (draft.length > 0) {
      setProblem("囲んでいる途中の部屋を、囲み終えてください");
      return;
    }
    const unnamed = rooms.findIndex(({ name }) => !name.trim());
    if (unnamed !== -1) {
      setFloorHeight(rooms[unnamed].floor_height_m);
      setSelected(unnamed);
      setProblem("部屋の名前を書いてください");
      return;
    }
    onSave(rooms);
  }

  const picture =
    map.status === "ready" &&
    map.pictures.find((row) => row.floorHeight === floorHeight);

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
          label="すること"
          choices={(Object.keys(TOOLS) as Tool[]).map((name) => ({
            value: name,
            name: TOOLS[name],
          }))}
          chosen={tool}
          onChoose={chooseTool}
        />
      </div>
      <div className="flex min-h-10 flex-wrap items-center gap-x-4 gap-y-2">
        {selected === null && (
          <p className="text-sm text-foreground/70">{HINTS[tool]}</p>
        )}
        {draft.length > 0 && (
          <SmallButton onClick={() => setDraft(draft.slice(0, -1))}>
            1 つ戻す
          </SmallButton>
        )}
        {selected !== null && (
          <>
            <label className="flex items-center gap-3 text-sm">
              部屋の名前
              <input
                key={selected}
                value={rooms[selected].name}
                onChange={({ target }) =>
                  change(
                    rooms.with(selected, {
                      ...rooms[selected],
                      name: target.value,
                    }),
                  )
                }
                // biome-ignore lint/a11y/noAutofocus: 囲み終えたら、続けて名前を書く
                autoFocus={!rooms[selected].name}
                className="w-40 rounded-lg bg-field px-4 py-2 text-base"
              />
            </label>
            <SmallButton
              onClick={() => {
                change(rooms.toSpliced(selected, 1));
                setSelected(null);
              }}
            >
              消す
            </SmallButton>
          </>
        )}
      </div>
      <div
        data-house-picture
        className="relative h-[calc(100dvh-27rem)] min-h-80 overflow-hidden rounded-lg bg-panel text-foreground"
      >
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
            // 図を押しても、名前の欄から文字の入力先が外れないようにする
            onMouseDown={(event) => event.preventDefault()}
          >
            {underlay(floorHeight)}
            <DrawnRooms
              rooms={rooms}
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
          部屋を保存する
        </button>
        <p role="status">{problem ?? notice}</p>
      </div>
    </div>
  );
}
