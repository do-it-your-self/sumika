// 画面に空けた場所に収まるように、どの文も全角で 27 文字までにする
const TOO_MANY_ATTEMPTS = "回数の上限に達しました。時間をおいて試してください";

const MESSAGES: Record<string, string> = {
  NotAuthorizedException: "メールアドレスかパスワードが違います",
  // 確認コードを入れる前にやめた人も、ログインすると続きに進める
  UsernameExistsException:
    "このメールアドレスは登録済みです。ログインしてください",
  InvalidPasswordException:
    "パスワードは、英小文字を含む 8 文字以上にしてください",
  // 書きかけのメールアドレスなど、ブラウザーの入力チェックを通ったもの
  InvalidParameterException:
    "入力の形が正しくありません。もう一度確かめてください",
  CodeMismatchException: "確認コードが違います",
  ExpiredCodeException: "確認コードの期限が切れました。送り直してください",
  LimitExceededException: TOO_MANY_ATTEMPTS,
  TooManyFailedAttemptsException: TOO_MANY_ATTEMPTS,
  TooManyRequestsException: TOO_MANY_ATTEMPTS,
  NetworkError: "つながりませんでした。通信の状態を確かめてください",
};

/** Cognito から返ったエラーを、画面に出す文にする。 */
export function describeError(error: Error): string {
  // 続けて間違えると、しばらくは正しいパスワードも断られる。
  // パスワードが違うときと同じ名前で返るので、文で見分ける
  if (error.message === "Password attempts exceeded") return TOO_MANY_ATTEMPTS;

  return (
    MESSAGES[error.name] ?? "うまくいきませんでした。時間をおいて試してください"
  );
}
