/** 会話を始めた日時。 */
export function describeStart(startedAt: string): string {
  return new Date(startedAt).toLocaleString("ja-JP", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}
