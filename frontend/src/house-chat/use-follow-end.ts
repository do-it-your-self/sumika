import { type RefObject, useLayoutEffect, useRef } from "react";

/** 一番下から、これだけ離れるまでは、一番下にいるものとして扱う（px） */
const NEAR_END = 40;

/**
 * 中身が増えたら、一番下まで送る。上に戻って読んでいる間は動かさない。
 * following が変わったときは、戻っていても一番下まで送る。
 * earlierCount が増えたときは、上に足されたので、読んでいた所が動かないように送る。
 */
export function useFollowEnd(
  listRef: RefObject<HTMLElement | null>,
  content: unknown,
  following: unknown,
  earlierCount = 0,
) {
  // 中身が前に変わったときの、一番下の位置。
  // scroll イベントは、画面が重いと次の中身より遅れて届くので使わない
  const endRef = useRef(0);
  const followingRef = useRef(following);
  const earlierCountRef = useRef(earlierCount);

  // biome-ignore lint/correctness/useExhaustiveDependencies: 中身は、変わったことだけを見る
  useLayoutEffect(() => {
    const list = listRef.current;
    if (!list) return;
    const end = list.scrollHeight - list.clientHeight;
    const wasAtEnd = endRef.current - list.scrollTop < NEAR_END;
    const isPrepended =
      earlierCountRef.current > 0 && earlierCount > earlierCountRef.current;
    if (wasAtEnd || following !== followingRef.current) list.scrollTop = end;
    else if (isPrepended) list.scrollTop += end - endRef.current;
    earlierCountRef.current = earlierCount;
    endRef.current = end;
    followingRef.current = following;
  }, [listRef, content, following, earlierCount]);
}
