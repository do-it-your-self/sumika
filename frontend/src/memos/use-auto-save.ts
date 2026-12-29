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
  /** saved は、残せている内容 */
  rewrite: (id: number, written: Written, saved?: Written) => Promise<unknown>;
  remove: (id: number) => Promise<unknown>;
}

/**
 * 書いたメモを、打つ手が止まるたびと、ノートが消えるときに残す。
 * 何か書くまでは残さず、全部消したら、残したメモも消す。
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
  const queue = useRef(Promise.resolve());

  const save = useCallback(() => {
    async function store() {
      const { written, create, rewrite, remove } = latest.current;
      let { id } = stored.current;
      if (isSame(stored.current.content, written)) return;
      try {
        if (isBlank(written)) {
          if (id !== null) await remove(id);
          stored.current = { id: null, content: written };
          setReport({ state: "untouched" });
          return;
        }
        setReport({ state: "saving" });
        if (id === null) id = await create(written);
        else await rewrite(id, written, stored.current.content);
        if (id === null) {
          setReport({ state: "outside" });
          return;
        }
        stored.current = { id, content: written };
        setReport({ state: "saved", saved: written });
      } catch {
        setReport({ state: "failed" });
      }
    }
    queue.current = queue.current.then(store);
  }, []);

  const { text, note_strokes, images } = options.written;
  // biome-ignore lint/correctness/useExhaustiveDependencies: 書いた内容が変わるたびに、待ち直す
  useEffect(() => {
    const timer = setTimeout(save, WAIT_MS);
    return () => clearTimeout(timer);
  }, [text, note_strokes, images, save]);

  let { state } = report;
  // 打ち足した分は、まだ残っていない
  if (state === "saved" && !isSame(report.saved, options.written)) {
    state = "saving";
  }

  // ノートが消えるときは、待たずに残す。残せなかった分は、消す前に、消すかを聞いてある
  const isStuck = useRef(false);
  isStuck.current = state === "failed" || state === "outside";
  useEffect(
    () => () => {
      if (!isStuck.current) save();
    },
    [save],
  );

  return { state, save };
}

function isSame(saved: Written | undefined, written: Written): boolean {
  return (
    saved !== undefined &&
    saved.text === written.text &&
    saved.note_strokes === written.note_strokes &&
    saved.images === written.images
  );
}

function isBlank({ text, note_strokes, images }: Written): boolean {
  return !text.trim() && note_strokes.length === 0 && images.length === 0;
}
