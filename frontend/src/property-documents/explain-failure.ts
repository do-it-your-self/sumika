/** API が文で返した、できなかった理由。つながらなかったときなど、文が無ければ undefined。 */
export function readReason(error: unknown): string | undefined {
  if (typeof error !== "object" || error === null) return undefined;
  if ("detail" in error && typeof error.detail === "string") {
    return error.detail;
  }
  return undefined;
}

/** API が理由を返したら試し直さず、すぐに知らせる。つながらなかったときだけ、3 回まで試し直す。 */
export function retryUnlessExplained(failureCount: number, error: unknown) {
  return !readReason(error) && failureCount < 3;
}
