import { type RefObject, useLayoutEffect, useRef } from "react";

/**
 * 選んでいたボタンが消えたら、代わりに fallback を選ぶ。何も選ばれていないと、
 * キーボードでは、画面の先頭からたどり直すことになる。
 * 返した関数を、ボタンを囲む要素の onFocus に渡す。
 */
export function useKeepFocus(fallbackRef: RefObject<HTMLElement | null>) {
  const focusedRef = useRef<Element>(null);

  // ボタンは、どの描き直しでも消えることがある
  useLayoutEffect(() => {
    if (!focusedRef.current || focusedRef.current.isConnected) return;
    focusedRef.current = null;
    if (document.activeElement === document.body) {
      fallbackRef.current?.focus({ preventScroll: true });
    }
  });

  return ({ target }: { target: Element }) => {
    focusedRef.current = target;
  };
}
