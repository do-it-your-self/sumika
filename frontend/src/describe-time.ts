/** 会話を始めた日時や、メモを書いた日時。 */
export function describeTime(time: string): string {
  return new Date(time).toLocaleString("ja-JP", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}
