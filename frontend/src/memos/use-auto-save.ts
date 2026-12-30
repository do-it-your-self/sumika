import { useCallback, useEffect, useRef, useState } from "react";
import type { Written } from "./compose-memo";

/** 打つ手が止まってから、残し始めるまで（ミリ秒） */
const WAIT_MS = 800;

/** 保存の様子。outside は、付箋を貼る家の表面が画面に無くて、残せなかった */
export type SaveState = "untouched" | "saving" | "saved" | "failed" | "outside";

interface AutoSaveOptions {
  written: Written;
  /** 前に残したメモを書き足すときの、番号と残してある内容 */
  kept?: { id: number; content: Written };
  /** はじめて残し、メモの番号を返す。付箋を貼る所が無ければ null */
  create: (written: Written) => Promise<number | null>;
  /** saved は、残せている内容 */
  rewrite: (id: number, written: Written, saved?: Written) => Promise<unknown>;
  remove: (id: number) => Promise<unknown>;
}

/**
 * 書いたメモを、打つ手が止まるたびと、ノートが消えるときに残す。
 * 新しいメモは、何か書くまでは残さず、全部消したら、残したメモも消す。
 * 前に残したメモは、空にしても消さない。discard で消す。
 */
export function useAutoSave(options: AutoSaveOptions) {
  const [report, setReport] = useState<{
    state: SaveState;
    saved?: Written;
  }>({ state: "untouched" });
  const latest = useRef(options);
  latest.current = options;
  // 残せた内容と、そのメモの番号
  const stored = useRef<{ id: number | null; content?: Written }>(
    options.kept ?? { id: null },
  );
  // 消した後は、残さない
  const isDiscarded = useRef(false);
  // 保存は 1 つずつ。重なると、同じメモが 2 つできる
  const queue = useRef(Promise.resolve());

  const save = useCallback(() => {
    async function store() {
      const { written, kept, create, rewrite, remove } = latest.current;
      let { id } = stored.current;
      if (isDiscarded.current) return;
      if (isSame(stored.current.content, written)) return;
      try {
        if (isBlank(written)) {
          // 打ち直している途中で空になっても、前に残したメモは消さない
          if (kept) return;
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

  /** 残したメモがあれば消して、この先は残さない。消せなければ失敗する */
  const discard = useCallback(async () => {
    isDiscarded.current = true;
    // 保存している途中なら、終わってから消す
    await queue.current;
    const { id } = stored.current;
    if (id === null) return;
    try {
      await latest.current.remove(id);
    } catch (error) {
      isDiscarded.current = false;
      throw error;
    }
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

  return { state, save, discard };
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
