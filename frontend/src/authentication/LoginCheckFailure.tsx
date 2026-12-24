interface LoginCheckFailureProps {
  /** API が返した理由。API につながらなかったときは無い */
  reason?: string;
}

/** API が、ログイン中の人を確かめられなかったときの知らせ。 */
export function LoginCheckFailure({ reason }: LoginCheckFailureProps) {
  return (
    <p role="alert" className="w-full text-red-300">
      {reason ??
        "ログインを確かめられませんでした。時間をおいても直らなければ、ログインし直してください"}
    </p>
  );
}
