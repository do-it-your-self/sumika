import type { PropertyDetail } from "../api";
import { Badge } from "./Badge";

const NAMES = { rent: "賃貸", sale: "売却" };

/** 賃貸か売却かのカプセル。 */
export function DealTypeBadge({
  dealType,
}: {
  dealType: PropertyDetail["deal_type"];
}) {
  return <Badge>{NAMES[dealType]}</Badge>;
}
