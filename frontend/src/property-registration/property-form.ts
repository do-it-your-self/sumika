import type { NewProperty, PropertyInformation } from "../api";

/** 空白のほかに、1 文字はある */
export const NOT_BLANK = ".*\\S.*";
// 全角の数字と、桁区切りのカンマも受け付ける
export const WHOLE_NUMBER = "[0-9０-９][0-9０-９,，]{0,14}";
export const POSITIVE_NUMBER =
  "(?=.*[1-9１-９])[0-9０-９]{1,7}([.．][0-9０-９]{1,2})?";

/** PropertyFields と DealFields に入力されたもの。 */
export function readBasics(
  form: FormData,
): Omit<PropertyInformation, "overview" | "category_ids"> {
  const read = (name: string) => String(form.get(name));

  return {
    name: read("name"),
    address: read("address"),
    deal_type: read("dealType") as NewProperty["deal_type"],
    // 空なら、価格はまだ決まっていない
    price_yen: readOptionalNumber(read("price")),
    layout: read("layout"),
    floor_area_m2: readNumber(read("floorArea")),
  };
}

/** フォームに入力された物件。 */
export function readNewProperty(form: FormData): NewProperty {
  const read = (name: string) => String(form.get(name));

  return {
    ...readBasics(form),
    published: read("published") === "yes",
    listed_at: new Date(read("listedAt")).toISOString(),
    scans: form.getAll("splat").map((id) => ({
      splat_file_id: Number(id),
      label: read(`label-${id}`),
      is_default: id === form.get("default"),
    })),
  };
}

export function readOptionalNumber(text: string): number | null {
  if (text === "") return null;
  return readNumber(text);
}

export function readNumber(text: string): number {
  return Number(text.normalize("NFKC").replaceAll(",", ""));
}

/** 日時の入力欄に入れる形にした、このパソコンの時刻。例：2027-01-10T10:00 */
export function toDateTimeInput(date: Date): string {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 16);
}

/** 登録できなかった理由。API が文で返したときは、その文を出す。 */
export function describeFailure(error: object): string {
  if ("detail" in error && typeof error.detail === "string") {
    return error.detail;
  }
  return "登録できませんでした。入力と通信の状態を確かめて、もう一度試してください";
}
