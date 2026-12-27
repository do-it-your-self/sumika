import type { QueryClient } from "@tanstack/react-query";
import { client } from "../api/client.gen";
import { getAccessToken } from "./cognito";
import { getDevelopmentToken, skipsLogin } from "./development-login";
import { forgetLoggedInUser } from "./logged-in-user";

/** ログインが要る API に、アクセストークンを付けて送るようにする。画面を描く前に、1 回だけ呼ぶ。 */
export function sendAccessToken(queryClient: QueryClient) {
  client.setConfig({
    auth: async () => {
      if (skipsLogin()) return getDevelopmentToken();
      const token = await getAccessToken();
      // ログインの期限が切れて、もう更新できない
      if (!token) forgetLoggedInUser(queryClient);
      return token;
    },
  });
}
