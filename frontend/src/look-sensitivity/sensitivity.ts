/** 視点の感度。1 がふつうで、2 なら、同じ操作で 2 倍向きが変わる */
export const DEFAULT_SENSITIVITY = 1;
export const MIN_SENSITIVITY = 0.3;
export const MAX_SENSITIVITY = 3;

/** ちょうどよい感度はマウスや画面で変わるので、アカウントではなく、ブラウザーに保存する */
const STORAGE_KEY = "look-sensitivity";

/** 保存してある感度。無いか、範囲の外なら、ふつうの感度にする。 */
export function readSensitivity(): number {
  const saved = Number(localStorage.getItem(STORAGE_KEY));
  if (saved >= MIN_SENSITIVITY && saved <= MAX_SENSITIVITY) return saved;
  return DEFAULT_SENSITIVITY;
}

export function saveSensitivity(sensitivity: number) {
  localStorage.setItem(STORAGE_KEY, String(sensitivity));
}
