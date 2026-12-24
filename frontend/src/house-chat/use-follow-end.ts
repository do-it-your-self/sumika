import { type RefObject, useEffect, useLayoutEffect, useRef } from "react";

/** 一番下から、これだけ離れるまでは、一番下にいるものとして扱う（px） */
const NEAR_END = 40;

/**
 * 中身が増えたら、一番下まで送る。上に戻って読んでいる間は動かさない。
 * following が変わったときは、戻っていても一番下まで送る。
 */
export function useFollowEnd(
  listRef: RefObject<HTMLElement | null>,
  content: unknown,
  following: unknown,
) {
  const isAtEndRef = useRef(true);

  useEffect(() => {
    const list = listRef.current;
    if (!list) return;
    const listening = new AbortController();
    list.addEventListener(
      "scroll",
      () => {
        const rest = list.scrollHeight - list.scrollTop - list.clientHeight;
        isAtEndRef.current = rest < NEAR_END;
      },
      { signal: listening.signal },
    );
    return () => listening.abort();
  }, [listRef]);

  // biome-ignore lint/correctness/useExhaustiveDependencies: 変わったことだけを見る
  useLayoutEffect(() => {
    isAtEndRef.current = true;
  }, [following]);

  // biome-ignore lint/correctness/useExhaustiveDependencies: 変わったことだけを見る
  useLayoutEffect(() => {
    const list = listRef.current;
    if (list && isAtEndRef.current) list.scrollTop = list.scrollHeight;
  }, [listRef, content, following]);
}
