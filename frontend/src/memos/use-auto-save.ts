import { useCallback, useEffect, useRef, useState } from "react";
import type { Written } from "./compose-memo";

/** 打つ手が止まってから、残し始めるまで（ミリ秒） */
const WAIT_MS = 800;

/** 保存の様子。outside は、札を立てる家の表面が画面に無くて、残せなかった */
export type SaveState = "untouched" | "saving" | "saved" | "failed" | "outside";

interface AutoSaveOptions {
  written: Written;
  /** はじめて残し、メモの番号を返す。札を立てる所が無ければ null */
  create: (written: Written) => Promise<number | null>;
  rewrite: (id: number, written: Written) => Promise<unknown>;
  remove: (id: number) => Promise<unknown>;
}

/**
 * 書いたメモを、打つ手が止まるたびと、閉じるときに残す。
 * 全部消したら、残したメモも消す。
 */
export function useAutoSave(options: AutoSaveOptions) {
  const [report, setReport] = useState<{
    state: SaveState;
    saved?: Written;
  }>({ state: "untouched" });
  const latest = useRef(options);
  latest.current = options;
  // 残せた内容と、そのメモの番号
  const stored = useRef<{ id: number | null; content?: Written }>({ id: null });
  // 保存は 1 つずつ。重なると、同じメモが 2 つできる
  const queue = useRef(Promise.resolve(true));
  const isGivenUp = useRef(false);

  const save = useCallback(() => {
    async function store(): Promise<boolean> {
      const { written, create, rewrite, remove } = latest.current;
      let { id } = stored.current;
      const isStored = isSame(stored.current.content, written);
      if (isGivenUp.current || isStored) return true;
      try {
        if (isBlank(written)) {
          if (id !== null) await remove(id);
          stored.current = { id: null, content: written };
          setReport({ state: "untouched" });
          return true;
        }
        setReport({ state: "saving" });
        if (id === null) id = await create(written);
        else await rewrite(id, written);
        if (id === null) {
          setReport({ state: "outside" });
          return false;
        }
        stored.current = { id, content: written };
        setReport({ state: "saved", saved: written });
        return true;
      } catch {
        setReport({ state: "failed" });
        return false;
      }
    }
    queue.current = queue.current.then(store);
    return queue.current;
  }, []);

  /** 残せていない分を、残さずに捨てる。 */
  const giveUp = useCallback(() => {
    isGivenUp.current = true;
  }, []);

  const { text, note_strokes } = options.written;
  // biome-ignore lint/correctness/useExhaustiveDependencies: 書いた内容が変わるたびに、待ち直す
  useEffect(() => {
    const timer = setTimeout(save, WAIT_MS);
    return () => clearTimeout(timer);
  }, [text, note_strokes, save]);

  let { state } = report;
  // 打ち足した分は、まだ残っていない
  if (state === "saved" && !isSame(report.saved, options.written)) {
    state = "saving";
  }

  // 閉じるときは、待たずに残す。残せなかった分は、閉じる前に、消すかを聞いてある
  const isStuck = useRef(false);
  isStuck.current = state === "failed" || state === "outside";
  useEffect(
    () => () => {
      if (!isStuck.current) save();
    },
    [save],
  );

  return { state, save, giveUp };
}

function isSame(saved: Written | undefined, written: Written): boolean {
  return (
    saved !== undefined &&
    saved.text === written.text &&
    saved.note_strokes === written.note_strokes
  );
}

function isBlank({ strokes, text, note_strokes }: Written): boolean {
  return strokes.length === 0 && !text.trim() && note_strokes.length === 0;
}
