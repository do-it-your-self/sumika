import { Check } from "lucide-react";
import { PictureVersions } from "./PictureVersions";
import type { Edit } from "./use-image-edits";

interface EditResultProps {
  edit: Edit;
  isOriginalShown: boolean;
  onOriginalShownChange: (isOriginalShown: boolean) => void;
  /** 残せなかった画像を、もう一度メモに残す */
  onSaveAgain: () => void;
  onContinue: () => void;
  onRestart: () => void;
}

/** 作った画像を元の画像と比べて、次にどうするかを選ぶ所。 */
export function EditResult({
  edit,
  isOriginalShown,
  onOriginalShownChange,
  onSaveAgain,
  onContinue,
  onRestart,
}: EditResultProps) {
  let shown: "edited" | "original" = "edited";
  if (isOriginalShown) shown = "original";
  return (
    <div className="grid gap-3">
      <div className="justify-self-start">
        <PictureVersions
          shown={shown}
          onChange={(version) => onOriginalShownChange(version === "original")}
        />
      </div>
      <p>
        AI が作ったイメージです。実物の部屋や、物の大きさとは違うことがあります
      </p>
      <MemoMark state={edit.memoState} onSaveAgain={onSaveAgain} />
      <div className="grid gap-2">
        <button
          type="button"
          onClick={onContinue}
          className="h-11 rounded-lg bg-accent px-4 font-bold text-background"
        >
          この画像に続けて指示する
        </button>
        <button
          type="button"
          onClick={onRestart}
          className="h-11 rounded-lg bg-field px-4 hover:bg-foreground/20"
        >
          元の画像からやり直す
        </button>
      </div>
    </div>
  );
}

interface MemoMarkProps {
  state: Edit["memoState"];
  onSaveAgain: () => void;
}

/** 作った画像を、メモに残せたか。 */
function MemoMark({ state, onSaveAgain }: MemoMarkProps) {
  if (state === "outside") {
    return (
      <p role="alert" className="text-alert">
        家が写っていない所なので、メモに残せませんでした
      </p>
    );
  }
  if (state === "failed") {
    return (
      <div className="flex min-h-10 items-center justify-between gap-2">
        <p role="alert" className="text-alert">
          メモに残せませんでした
        </p>
        <button
          type="button"
          onClick={onSaveAgain}
          className="shrink-0 px-2 leading-10 underline"
        >
          もう一度残す
        </button>
      </div>
    );
  }
  return (
    <p role="status" className="flex min-h-10 items-center gap-1.5">
      {state === "saving" && "メモに残しています"}
      {state === "saved" && (
        <>
          <Check aria-hidden="true" className="size-5 text-accent" />
          メモに残しました
        </>
      )}
    </p>
  );
}
