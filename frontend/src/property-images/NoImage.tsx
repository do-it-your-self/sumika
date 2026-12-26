import { Info } from "lucide-react";

/** 物件に画像が無いときに、画像の代わりに出す。 */
export function NoImage() {
  return (
    <p className="grid justify-items-center gap-2 text-balance px-2 text-center text-foreground/70 text-sm">
      <Info aria-hidden="true" className="size-8" />
      画像はありません
    </p>
  );
}
