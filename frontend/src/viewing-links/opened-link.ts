// 今開いている、内見用の URL とパスワード。
// 次に開いたときはもう一度入力してもらうので、ブラウザーには保存せず、この画面を開いている間だけ覚える
let credential: string | undefined;

/** API に、アクセストークンの代わりに送る値。内見用の URL を開いていなければ undefined。 */
export function openedLinkCredential(): string | undefined {
  return credential;
}

/** これからの API のリクエストに、URL とパスワードを付ける。 */
export function openLink(token: string, password: string) {
  // 形は backend/app/viewing_links/opened_link.py と同じにする。
  // ヘッダーに入れられない文字が URL にあっても、使えない URL として API に断ってもらう
  credential = `viewing-link:${encodeURIComponent(token)}:${password}`;
}

export function closeLink() {
  credential = undefined;
}
