import { useEffect, useRef, useState } from "react";
import type { ImageEditRequest, NewMemo } from "../api";
import type { Stroke } from "../handwriting/strokes";
import type { SplatScene } from "../house-viewer/splat-scene";
import { composeMemo } from "../memos/compose-memo";
import { useMemos } from "../memos/use-memos";
import { requestEdit } from "./request-edit";
import { drawMarkup, type ScreenPicture } from "./screen-picture";

/** 作った画像。 */
export interface Edit {
  id: number;
  /** 変える前の、最初の画面。続けて変えたときも替わらない */
  original: ScreenPicture;
  /** 作った画像。JPEG を Base64 にしたもの */
  picture: string;
  /** outside は、札を立てる家の表面が画面に無くて、メモに残せなかった */
  memoState: "saving" | "saved" | "failed" | "outside";
  memo: NewMemo | null;
}

export interface EditOrder {
  instruction: string;
  strokes: Stroke[];
  screen: ScreenPicture;
  /** 続けて変える画像。無ければ、画面から作る */
  base?: Edit;
}

/** 画像を作り、作るたびにメモに残す。画面から消えたら、作りかけの画像は受け取らない。 */
export function useImageEdits(propertyId: number, scene: SplatScene) {
  const { creation } = useMemos(propertyId);
  const [edits, setEdits] = useState<Edit[]>([]);
  const [isCreating, setIsCreating] = useState(false);
  const [failure, setFailure] = useState<string>();
  const creatingRef = useRef<AbortController | null>(null);
  const countRef = useRef(0);
  const savingRef = useRef(new Set<number>());

  useEffect(() => () => creatingRef.current?.abort(), []);

  async function saveMemo(id: number, memo: NewMemo) {
    // 続けて 2 回押されても、メモは 1 つだけ残す
    if (savingRef.current.has(id)) return;
    savingRef.current.add(id);
    const mark = (memoState: Edit["memoState"]) =>
      setEdits((all) =>
        all.map((one) => {
          if (one.id === id) return { ...one, memoState };
          return one;
        }),
      );
    mark("saving");
    try {
      await creation.mutateAsync({
        path: { property_id: propertyId },
        body: memo,
      });
      mark("saved");
    } catch {
      mark("failed");
    }
    savingRef.current.delete(id);
  }

  /** 作れたら、作った画像を返す。 */
  async function create(order: EditOrder): Promise<Edit | undefined> {
    // 続けて 2 回押されても、1 回だけ送る
    if (creatingRef.current) return;
    const creating = new AbortController();
    creatingRef.current = creating;
    setIsCreating(true);
    setFailure(undefined);

    const { instruction, strokes, screen, base } = order;
    const original = base?.original ?? screen;
    const body: ImageEditRequest = {
      picture: base?.picture ?? screen.picture,
      markup: drawMarkup(original, strokes),
      instruction,
    };
    const written = composeMemo(
      scene,
      { strokes, objectId: null },
      { text: instruction, note_strokes: [], images: [] },
    );
    const result = await requestEdit(propertyId, body, creating.signal);
    if (creating.signal.aborted) return;
    creatingRef.current = null;
    setIsCreating(false);
    if ("failure" in result) {
      setFailure(result.failure);
      return;
    }

    countRef.current += 1;
    const { picture } = result;
    const edit: Edit = {
      id: countRef.current,
      original,
      picture,
      memoState: "outside",
      memo: null,
    };
    if (written) {
      edit.memoState = "saving";
      edit.memo = {
        ...written,
        original_picture: original.picture,
        edited_picture: picture,
      };
    }
    setEdits((all) => [...all, edit]);
    if (edit.memo) void saveMemo(edit.id, edit.memo);
    return edit;
  }

  /** 残せなかった画像を、もう一度メモに残す。 */
  function saveAgain() {
    for (const { id, memo, memoState } of edits) {
      if (memo && memoState === "failed") void saveMemo(id, memo);
    }
  }

  return { edits, isCreating, failure, create, saveAgain };
}
