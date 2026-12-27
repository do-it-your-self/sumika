import type { PropertyDetail } from "../api";

/** 価格を、賃貸か売却かと合わせて書く。 */
export function describePrice({
  deal_type,
  price_yen,
}: Pick<PropertyDetail, "deal_type" | "price_yen">): string {
  const deal = { rent: "賃貸", sale: "売却" }[deal_type];
  if (price_yen === null) return `${deal} 価格未定`;

  const price = formatYen(price_yen);
  if (deal_type === "rent") return `${deal} 月 ${price}`;
  return `${deal} ${price}`;
}

export function formatYen(amount: number): string {
  return `${amount.toLocaleString("ja-JP")} 円`;
}

/** 一般ユーザーにまだ見えない物件なら、その理由。見えていれば undefined。 */
export function describeHidden(
  { published, listed_at }: Pick<PropertyDetail, "published" | "listed_at">,
  now = new Date(),
): string | undefined {
  if (!published) return "非公開";
  const listedAt = new Date(listed_at);
  if (listedAt <= now) return undefined;
  const start = listedAt.toLocaleString("ja-JP", {
    dateStyle: "medium",
    timeStyle: "short",
  });
  return `${start} から掲載`;
}
