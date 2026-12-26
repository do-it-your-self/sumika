import { ChevronLeft, ChevronRight, X } from "lucide-react";
import {
  type KeyboardEvent,
  type ReactNode,
  useEffect,
  useRef,
  useState,
} from "react";
import { LargeImage } from "./LargeImage";

const BUTTON_STYLE =
  "grid size-11 place-items-center rounded-full bg-black/50 text-white hover:bg-black/80";

interface ImageDialogProps {
  name: string;
  imageIds: number[];
  onClose: () => void;
  /** いま出している画像を消すボタン。消せない人には渡さない */
  renderDelete?: (imageId: number) => ReactNode;
}

/** 物件の画像を、画面いっぱいに出すダイアログ。複数あれば、左右のボタンか矢印キーで切り替える。 */
export function ImageDialog({
  name,
  imageIds,
  onClose,
  renderDelete,
}: ImageDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const [chosen, setChosen] = useState(0);
  // 最後の画像を消したら、その前の画像を出す
  const index = Math.min(chosen, imageIds.length - 1);
  const hasSeveral = imageIds.length > 1;

  useEffect(() => dialogRef.current?.showModal(), []);
  // 開いた直後に Enter を押しても、画像を消すボタンが動かないようにする。
  // 消したあとも、押したボタンと一緒にフォーカスが無くなって、矢印キーが効かなくならないようにする
  // biome-ignore lint/correctness/useExhaustiveDependencies: 画像が消えるたびに移す
  useEffect(() => closeRef.current?.focus(), [imageIds.length]);

  /** 端まで来たら、反対の端へ回る。 */
  function turn(step: number) {
    setChosen((index + step + imageIds.length) % imageIds.length);
  }

  function turnWithKey({ key }: KeyboardEvent) {
    if (key === "ArrowLeft") turn(-1);
    if (key === "ArrowRight") turn(1);
  }

  return (
    <dialog
      ref={dialogRef}
      aria-label={`${name} の画像`}
      onClose={onClose}
      onKeyDown={turnWithKey}
      className="m-0 size-full max-h-none max-w-none bg-black text-white"
    >
      <div className="relative grid size-full place-items-center">
        <LargeImage
          key={imageIds[index]}
          id={imageIds[index]}
          label={`${name} の画像 ${index + 1}`}
          className="absolute inset-0 size-full object-contain"
        />
        <div className="absolute inset-x-3 top-3 flex items-center justify-end gap-2">
          {hasSeveral && (
            <p className="mr-auto rounded-full bg-black/50 px-4 leading-11">
              {index + 1} / {imageIds.length}
            </p>
          )}
          {renderDelete?.(imageIds[index])}
          <button
            ref={closeRef}
            type="button"
            aria-label="閉じる"
            onClick={() => dialogRef.current?.close()}
            className={BUTTON_STYLE}
          >
            <X aria-hidden="true" className="size-6" />
          </button>
        </div>
        {hasSeveral && (
          <>
            <button
              type="button"
              aria-label="前の画像"
              onClick={() => turn(-1)}
              className={`absolute left-3 ${BUTTON_STYLE}`}
            >
              <ChevronLeft aria-hidden="true" className="size-7" />
            </button>
            <button
              type="button"
              aria-label="次の画像"
              onClick={() => turn(1)}
              className={`absolute right-3 ${BUTTON_STYLE}`}
            >
              <ChevronRight aria-hidden="true" className="size-7" />
            </button>
          </>
        )}
      </div>
    </dialog>
  );
}
