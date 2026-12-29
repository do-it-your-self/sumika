import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { CircleGuide } from "../circling/CircleGuide";
import type { Stroke } from "../handwriting/strokes";
import { WritingSurface } from "../handwriting/WritingSurface";
import type { SplatScene } from "../house-viewer/splat-scene";
import { EditForm } from "./EditForm";
import { EditResult } from "./EditResult";
import { ImageEditPanel, type PanelPlace } from "./ImageEditPanel";
import { captureScreen, type ScreenPicture } from "./screen-picture";
import { type Edit, useImageEdits } from "./use-image-edits";

interface ImageEditLayerProps {
  propertyId: number;
  scene: SplatScene;
  /** メモに残せなかった画像があるかが変わったとき */
  onUnsavedChange: (hasUnsaved: boolean) => void;
  panel: PanelPlace;
}

/** 止めた家の画面を元に、壁紙や家具を変えた画像を作る。作った画像は、家の表示の上に重ねる。 */
export function ImageEditLayer({
  propertyId,
  scene,
  onUnsavedChange,
  panel,
}: ImageEditLayerProps) {
  const { edits, isCreating, failure, create, saveAgain } = useImageEdits(
    propertyId,
    scene,
  );
  const [screen, setScreen] = useState<ScreenPicture>();
  const [strokes, setStrokes] = useState<Stroke[]>([]);
  // 家に重ねている画像。無い間は、家をそのまま見せる
  const [shownId, setShownId] = useState<Edit["id"]>();
  const [isReviewing, setIsReviewing] = useState(false);
  const [isOriginalShown, setIsOriginalShown] = useState(false);
  const shown = edits.find(({ id }) => id === shownId);

  // 画面の大きさが変わると描き直すので、そのたびに取り込み直す
  useEffect(() => scene.onDraw(() => setScreen(captureScreen(scene))), [scene]);

  const hasUnsaved = edits.some(
    ({ memoState }) => memoState === "failed" || memoState === "outside",
  );
  useEffect(() => onUnsavedChange(hasUnsaved), [hasUnsaved, onUnsavedChange]);

  async function createPicture(instruction: string) {
    if (!screen) return;
    const edit = await create({ instruction, strokes, screen, base: shown });
    if (!edit) return;
    setStrokes([]);
    setShownId(edit.id);
    setIsOriginalShown(false);
    setIsReviewing(true);
  }

  return (
    <>
      {shown && !isOriginalShown && (
        <img
          src={toUrl(shown.picture)}
          alt="AI が作ったイメージ"
          className="pointer-events-none absolute inset-0 size-full object-cover"
        />
      )}
      {!isReviewing && (
        // 作っている間は、送った線が分かるように、書き足せないようにして残す
        <div inert={isCreating}>
          <WritingSurface
            label="変える所を囲む所"
            strokes={strokes}
            onChange={setStrokes}
          />
          {strokes.length > 0 && (
            <button
              type="button"
              disabled={isCreating}
              onClick={() => setStrokes([])}
              className="absolute top-28 left-4 rounded-full bg-panel px-4 text-sm leading-10 shadow-md enabled:hover:bg-field disabled:opacity-60"
            >
              囲みを消す
            </button>
          )}
          {strokes.length === 0 && (
            <CircleGuide>変えたい場所をペンで囲んでください</CircleGuide>
          )}
        </div>
      )}
      {panel.place &&
        createPortal(
          <ImageEditPanel panel={panel}>
            {shown && isReviewing && (
              <EditResult
                edit={shown}
                isOriginalShown={isOriginalShown}
                onOriginalShownChange={setIsOriginalShown}
                onSaveAgain={saveAgain}
                onContinue={() => {
                  setIsOriginalShown(false);
                  setIsReviewing(false);
                }}
                onRestart={() => {
                  setShownId(undefined);
                  setIsOriginalShown(false);
                  setIsReviewing(false);
                }}
              />
            )}
            {screen && !isReviewing && (
              <EditForm
                picture={toUrl(shown?.picture ?? screen.picture)}
                isCircled={strokes.length > 0}
                isCreating={isCreating}
                failure={failure}
                onCreate={createPicture}
              />
            )}
          </ImageEditPanel>,
          panel.place,
        )}
    </>
  );
}

function toUrl(picture: string): string {
  return `data:image/jpeg;base64,${picture}`;
}
