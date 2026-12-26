import { useLocation } from "react-router";

/** 物件の管理から内見を開くリンクの state に渡す。「一覧へ戻る」で、物件の管理へ戻る。 */
export const RETURN_TO_COMPANY = { listPath: "/company" };

/** 内見の「一覧へ戻る」の行き先。開いたリンクが決めていなければ、物件一覧。 */
export function useListToReturn(): string {
  // state はブラウザーの履歴に残るので、読み込み直しても変わらない
  const { state } = useLocation();
  return state?.listPath ?? "/";
}
