import { Plus } from "lucide-react";
import { Link } from "react-router";

/** 物件の一覧の末尾に置く、物件を登録する画面への枠。大きさは、物件のカードにそろえる。 */
export function NewPropertyLink() {
  return (
    <Link
      to="/properties/new"
      className="flex h-full min-h-36 items-center justify-center gap-2 rounded-3xl border-2 border-wood/50 border-dashed font-bold text-sm text-wood hover:border-wood hover:bg-panel"
    >
      <Plus aria-hidden="true" className="size-5" />
      物件を登録する
    </Link>
  );
}
