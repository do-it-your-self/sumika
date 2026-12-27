import type { CategoryDetail } from "../api";
import { Badge } from "./Badge";

/** 物件に付けたカテゴリーのカプセルの並び。付いていなければ、何も出さない。 */
export function CategoryBadges({
  categories,
}: {
  categories: CategoryDetail[];
}) {
  if (categories.length === 0) return null;
  return (
    <ul aria-label="カテゴリー" className="flex flex-wrap gap-1.5">
      {categories.map(({ id, name }) => (
        <li key={id} className="flex min-w-0">
          <Badge>{name}</Badge>
        </li>
      ))}
    </ul>
  );
}
