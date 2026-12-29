import { MoveDiagonal2, X } from "lucide-react";
import { type PointerEvent, useRef } from "react";
import { PAPER_UNIT } from "../handwriting/WritingSurface";
import type { PastedImage, Place } from "./note-paper";

/** これより小さくすると、角のボタンが重なる */
const MIN_WIDTH = 0.25;

interface NoteImagesProps {
  images: PastedImage[];
  /** 動かしたり消したりできる。手書きの間は、上から線を書くので、できない */
  isMovable: boolean;
  onGrab: () => void;
  onPlace: (id: string, place: Place) => void;
  onRemove: (id: string) => void;
}

/** 紙に貼った画像。紙の中に置く。 */
export function NoteImages({ images, ...handlers }: NoteImagesProps) {
  return images.map((image) => (
    <NoteImageBox key={image.id} image={image} {...handlers} />
  ));
}

type NoteImageBoxProps = Omit<NoteImagesProps, "images"> & {
  image: PastedImage;
};

/** 掴んでいる間の、指と掴んだときの画像 */
interface Grip {
  pointerId: number;
  isResizing: boolean;
  from: [number, number];
  image: PastedImage;
  hasMoved: boolean;
}

function NoteImageBox({
  image,
  isMovable,
  onGrab,
  onPlace,
  onRemove,
}: NoteImageBoxProps) {
  const gripRef = useRef<Grip>(null);
  const { id, x, y, width, ratio, data } = image;

  function grab(event: PointerEvent<HTMLElement>, isResizing: boolean) {
    if (!isMovable || gripRef.current || event.button !== 0) return;
    event.preventDefault();
    event.stopPropagation();
    event.currentTarget.setPointerCapture(event.pointerId);
    gripRef.current = {
      pointerId: event.pointerId,
      isResizing,
      from: [event.clientX, event.clientY],
      image,
      hasMoved: false,
    };
  }

  function move(event: PointerEvent<HTMLElement>) {
    const grip = gripRef.current;
    if (!grip || event.pointerId !== grip.pointerId) return;
    const [left, top] = grip.from;
    const right = (event.clientX - left) / PAPER_UNIT;
    const down = (event.clientY - top) / PAPER_UNIT;
    // 押して離すだけでは、戻る先を増やさない
    if (!grip.hasMoved) {
      grip.hasMoved = true;
      onGrab();
    }
    const { x, y, width } = grip.image;
    if (grip.isResizing) {
      onPlace(id, { x, y, width: Math.max(MIN_WIDTH, width + right) });
      return;
    }
    onPlace(id, {
      x: Math.max(0, x + right),
      y: Math.max(0, y + down),
      width,
    });
  }

  function release(event: PointerEvent<HTMLElement>) {
    if (gripRef.current?.pointerId === event.pointerId) gripRef.current = null;
  }

  let hold = "";
  if (isMovable) hold = "pointer-events-auto cursor-move touch-none";

  return (
    <div
      className={`absolute select-none ${hold}`}
      style={{
        left: x * PAPER_UNIT,
        top: y * PAPER_UNIT,
        width: width * PAPER_UNIT,
      }}
      onPointerDown={(event) => grab(event, false)}
      onPointerMove={move}
      onLostPointerCapture={release}
    >
      <img
        src={`data:image/jpeg;base64,${data}`}
        alt="貼った画像"
        draggable={false}
        className="block w-full"
        style={{ aspectRatio: 1 / ratio }}
      />
      {isMovable && (
        <>
          <button
            type="button"
            aria-label="画像を消す"
            title="画像を消す"
            onPointerDown={(event) => event.stopPropagation()}
            onClick={() => onRemove(id)}
            className="absolute top-1 right-1 grid size-8 place-content-center rounded-full bg-panel shadow-md"
          >
            <X aria-hidden="true" className="size-4" />
          </button>
          <button
            type="button"
            aria-label="画像の大きさを変える"
            title="画像の大きさを変える"
            onPointerDown={(event) => grab(event, true)}
            className="absolute right-1 bottom-1 grid size-8 cursor-nwse-resize touch-none place-content-center rounded-full bg-panel shadow-md"
          >
            <MoveDiagonal2 aria-hidden="true" className="size-4 -scale-x-100" />
          </button>
        </>
      )}
    </div>
  );
}
