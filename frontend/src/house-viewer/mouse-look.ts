import { isTextField } from "./walk-keys";

interface MouseLookListener {
  /** 捕まえている間に、マウスが動いた量（px） */
  onMove: (movedX: number, movedY: number) => void;
  onCapturedChange: (isCaptured: boolean) => void;
}

/** マウスを捕まえられるブラウザーか。iPhone と iPad では捕まえられない。 */
export function canCaptureMouse(): boolean {
  return "requestPointerLock" in Element.prototype;
}

/**
 * element を押すとマウスを捕まえ、動いた量を知らせる。Esc か Alt で放す。
 * Alt は押している間だけ放し、離すと捕まえ直す。ただし、放している間に
 * element の外を操作したら、次に element を押すまで放したままにする。
 * 返した関数で、マウスを放し、リスナーを外す。
 */
export function listenToMouseLook(
  element: HTMLElement,
  { onMove, onCapturedChange }: MouseLookListener,
): () => void {
  const listening = new AbortController();
  const { signal } = listening;
  /** 捕まえていたマウスを、Alt で放している間 */
  let isAltHeld = false;
  let capturesAgain = false;

  const isCaptured = () => document.pointerLockElement === element;

  function capture() {
    // Esc の直後は、ブラウザーが断る。もう一度押せば捕まえられる
    Promise.resolve(element.requestPointerLock()).catch(() => {});
  }

  function noticeOperation({ target }: Event) {
    if (target !== element) capturesAgain = false;
  }

  element.addEventListener(
    "pointerdown",
    (event) => {
      if (event.pointerType !== "mouse" || event.button !== 0) return;
      if (!isCaptured() && !isAltHeld) capture();
    },
    { signal },
  );
  element.addEventListener(
    "pointermove",
    (event) => {
      if (isCaptured()) onMove(event.movementX, event.movementY);
    },
    { signal },
  );
  document.addEventListener(
    "pointerlockchange",
    () => onCapturedChange(isCaptured()),
    { signal },
  );

  window.addEventListener(
    "keydown",
    (event) => {
      if (event.key !== "Alt") return;
      if (isCaptured() && !isAltHeld) {
        isAltHeld = true;
        capturesAgain = true;
        document.exitPointerLock();
      }
      // そのままでは、ブラウザーのメニューが選ばれ、続けて押したキーで歩けない
      if (isAltHeld) event.preventDefault();
    },
    { signal },
  );
  window.addEventListener(
    "keyup",
    (event) => {
      if (event.key !== "Alt" || !isAltHeld) return;
      event.preventDefault();
      isAltHeld = false;
      if (capturesAgain) capture();
    },
    { signal },
  );
  // Alt + Tab でほかのウィンドウへ移ると、keyup が届かない
  window.addEventListener(
    "blur",
    () => {
      isAltHeld = false;
    },
    { signal },
  );
  window.addEventListener("pointerdown", noticeOperation, {
    signal,
    capture: true,
  });
  window.addEventListener("wheel", noticeOperation, {
    signal,
    capture: true,
    passive: true,
  });
  window.addEventListener(
    "focusin",
    ({ target }) => {
      if (!isTextField(target)) return;
      capturesAgain = false;
      if (isCaptured()) document.exitPointerLock();
    },
    { signal },
  );

  return () => {
    listening.abort();
    if (isCaptured()) document.exitPointerLock();
  };
}
