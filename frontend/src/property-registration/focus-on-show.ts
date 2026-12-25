/** 画面の中身が替わったことが読み上げで分かるように、出てきた見出しへ移る。ref に渡す。 */
export function focusOnShow(heading: HTMLElement | null) {
  heading?.focus();
}
