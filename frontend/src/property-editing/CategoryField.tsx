import { Plus } from "lucide-react";
import type { CategoryDetail } from "../api";
import { CategoryBadges } from "../properties/CategoryBadges";

interface CategoryFieldProps {
  chosen: CategoryDetail[];
  /** 選ぶダイアログを開く */
  onOpen: () => void;
}

/** 物件に付けるカテゴリーと、選ぶダイアログを開くボタン。 */
export function CategoryField({ chosen, onOpen }: CategoryFieldProps) {
  return (
    <fieldset className="wrap-anywhere grid min-w-0 justify-items-start gap-3">
      <legend className="mb-2 text-foreground/70 text-sm">カテゴリー</legend>
      <CategoryBadges categories={chosen} />
      <button
        type="button"
        aria-haspopup="dialog"
        onClick={onOpen}
        className="flex items-center gap-1.5 rounded-full bg-field px-4 text-sm leading-10 hover:bg-foreground/20"
      >
        <Plus aria-hidden="true" className="size-4" />
        カテゴリーの追加
      </button>
    </fieldset>
  );
}
