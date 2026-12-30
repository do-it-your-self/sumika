import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import type { MemoDetail } from "../api";
import type { HousePoint, SplatScene } from "../house-viewer/splat-scene";
import { stickyColorOf } from "./sticky-color";
import { drawStickyFace } from "./sticky-face";

/**
 * メモを、中身を書いた付箋にして家の表面に貼る。それぞれの付箋の真ん中の位置を、メモの番号ごとに返す。
 * isShown が false の間は外す。囲んだ所の画像に、付箋が写らないようにするため。
 */
export function useStickyNotes(
  scene: SplatScene,
  memos: MemoDetail[],
  isShown: boolean,
): Map<number, HousePoint> {
  const queryClient = useQueryClient();
  const [spots, setSpots] = useState(() => new Map<number, HousePoint>());
  // 貼ってある付箋に書いたメモ。変わったメモだけを、書き直すため
  const writtenRef = useRef(new Map<number, MemoDetail>());
  // 文を書き直しただけでは、貼り直さない
  const places = memos.map(({ id, anchor }) => `${id}:${anchor}`).join(" ");

  // biome-ignore lint/correctness/useExhaustiveDependencies: メモは、枚数と場所が変わったことだけを見る
  useEffect(() => {
    if (!isShown) return;
    const notes = memos.map(({ id, anchor, viewpoint }) => ({
      id,
      point: anchor,
      seenFrom: viewpoint,
      color: stickyColorOf(id),
    }));
    setSpots(scene.stick(notes));
    return () => {
      scene.stick([]);
      writtenRef.current.clear();
    };
  }, [scene, places, isShown]);

  // biome-ignore lint/correctness/useExhaustiveDependencies: 貼り直すと白紙に戻るので、places が変わったときも書く
  useEffect(() => {
    if (!isShown) return;
    const written = writtenRef.current;
    for (const memo of memos) {
      if (written.get(memo.id) === memo) continue;
      written.set(memo.id, memo);
      void drawStickyFace(memo, queryClient).then((face) => {
        // 描いている間に、書き直されたり、外されたりしたら、使わない
        if (written.get(memo.id) === memo) scene.writeOnNote(memo.id, face);
      });
    }
  }, [scene, memos, places, isShown, queryClient]);

  return spots;
}
