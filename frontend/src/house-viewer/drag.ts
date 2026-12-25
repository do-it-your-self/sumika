/**
 * 要素の上のドラッグのうち、accepts が選んだものを、動いた量（px）とポインターの種類で知らせる。
 * 返した関数でリスナーを外す。
 */
export function listenToDrag(
  element: HTMLElement,
  accepts: (event: PointerEvent) => boolean,
  onDrag: (movedX: number, movedY: number, pointerType: string) => void,
): () => void {
  const listening = new AbortController();
  const { signal } = listening;
  // 2 本目の指で向きが飛ばないように、先に触れた 1 つだけを追う
  let held: { pointerId: number; x: number; y: number } | null = null;

  function hold(event: PointerEvent) {
    held = { pointerId: event.pointerId, x: event.clientX, y: event.clientY };
  }

  element.addEventListener(
    "pointerdown",
    (event) => {
      if (held || event.button !== 0 || !accepts(event)) return;
      element.setPointerCapture(event.pointerId);
      hold(event);
    },
    { signal },
  );
  element.addEventListener(
    "pointermove",
    (event) => {
      if (!held || held.pointerId !== event.pointerId) return;
      const { clientX, clientY, pointerType } = event;
      onDrag(clientX - held.x, clientY - held.y, pointerType);
      hold(event);
    },
    { signal },
  );
  // 離したときも、途中で取り消されたときも届く
  element.addEventListener(
    "lostpointercapture",
    (event) => {
      if (held?.pointerId === event.pointerId) held = null;
    },
    { signal },
  );

  return () => listening.abort();
}
