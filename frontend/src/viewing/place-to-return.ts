import { useLocation } from "react-router";

/** 内見を開くリンクの state に渡す。内見の左上のボタンで、この画面へ戻る。 */
export function returnTo(path: string) {
  return { returnPath: path };
}

/** 内見の左上のボタンの行き先と名前。開いたリンクが決めていなければ、物件一覧。 */
export function usePlaceToReturn() {
  // state はブラウザーの履歴に残るので、読み込み直しても変わらない
  const { state } = useLocation();
  if (state?.returnPath) return { path: state.returnPath, name: "物件へ戻る" };
  return { path: "/", name: "一覧へ戻る" };
}
