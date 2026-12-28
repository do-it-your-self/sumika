import { combineInputs, type WalkInput } from "./viewpoint";

/** 歩くキー。文字ではなくキーの位置で見分けるので、日本語入力の間も歩ける。 */
const WALK_KEYS = new Map<string, Partial<WalkInput>>([
  ["KeyW", { forward: 1 }],
  ["ArrowUp", { forward: 1 }],
  ["KeyS", { forward: -1 }],
  ["ArrowDown", { forward: -1 }],
  ["KeyA", { right: -1 }],
  ["KeyD", { right: 1 }],
  ["ArrowLeft", { turn: 1 }],
  ["ArrowRight", { turn: -1 }],
  ["ShiftLeft", { isRunning: true }],
  ["ShiftRight", { isRunning: true }],
]);

/** 押しているキーを歩く操作に直して知らせる。返した関数でリスナーを外す。 */
export function listenToWalkKeys(
  onChange: (input: WalkInput) => void,
): () => void {
  const pressed = new Map<string, Partial<WalkInput>>();
  const listening = new AbortController();
  const { signal } = listening;

  function notify() {
    onChange(combineInputs(pressed.values()));
  }

  // チャットの答えを、キーボードで読んでいる間。矢印キーは、答えを読み進めるのに使う。
  // マウスで選んだだけなら、続けて矢印キーで歩けるようにする。ブラウザーは、キーを
  // 押した時点でキーボードの操作とみなすので、選んだ時に見分けておく
  let isReadingLog = false;
  window.addEventListener(
    "focusin",
    ({ target }) => {
      isReadingLog = isSelectedInLog(target);
    },
    { signal },
  );
  window.addEventListener(
    "focusout",
    () => {
      isReadingLog = false;
    },
    { signal },
  );
  window.addEventListener(
    "keydown",
    (event) => {
      // Ctrl + S などは、ブラウザーの操作として通す
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      if (isTextField(event.target)) return;
      if (isReadingLog && event.code.startsWith("Arrow")) return;
      const input = WALK_KEYS.get(event.code);
      if (!input) return;
      pressed.set(event.code, input);
      notify();
    },
    { signal },
  );
  window.addEventListener(
    "keyup",
    (event) => {
      if (pressed.delete(event.code)) notify();
    },
    { signal },
  );
  // ほかのウィンドウへ移ると keyup が届かないので、全部離したことにする
  window.addEventListener(
    "blur",
    () => {
      pressed.clear();
      notify();
    },
    { signal },
  );

  return () => listening.abort();
}

/** 文字を打つ所。ここで押したキーでは歩かない。 */
export function isTextField(target: EventTarget | null): boolean {
  return (
    target instanceof Element &&
    target.matches("input, textarea, [contenteditable=true]")
  );
}

/** チャットの答えの一覧か、その中のボタンが、キーボードで選ばれた。 */
function isSelectedInLog(target: EventTarget | null): boolean {
  if (!(target instanceof Element)) return false;
  return target.matches("[role=log]:focus-visible, [role=log] :focus-visible");
}
