import type { QueryClient } from "@tanstack/react-query";
import { client } from "../api/client.gen";
import { openedLinkCredential } from "../viewing-links/opened-link";
import { getAccessToken } from "./cognito";
import { getDevelopmentToken, skipsLogin } from "./development-login";
import { forgetLoggedInUser } from "./logged-in-user";

/**
 * ログインが要る API に、アクセストークンを付けて送るようにする。画面を描く前に、1 回だけ呼ぶ。
 * 内見用の URL を開いている間は、ログインしていても、代わりに URL とパスワードを送る。
 */
export function sendAccessToken(queryClient: QueryClient) {
  client.setConfig({
    auth: async () => {
      const opened = openedLinkCredential();
      if (opened) return opened;
      if (skipsLogin()) return getDevelopmentToken();
      const token = await getAccessToken();
      // ログインの期限が切れて、もう更新できない
      if (!token) forgetLoggedInUser(queryClient);
      return token;
    },
  });
}
