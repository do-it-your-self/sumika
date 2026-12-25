import {
  type Query,
  type QueryClient,
  queryOptions,
} from "@tanstack/react-query";
import { getLoggedInUser } from "./cognito";
import { getDevelopmentUser, skipsLogin } from "./development-login";

/** ログイン中の人。ログインしていなければ null。 */
export const loggedInUserOptions = queryOptions({
  queryKey: ["loggedInUser"],
  queryFn: () => (skipsLogin() ? getDevelopmentUser() : getLoggedInUser()),
  // 変わるのはログインとログアウトのときだけで、そのたびに知らせる
  staleTime: Number.POSITIVE_INFINITY,
  // 通信の失敗は Amplify が試し直すので、重ねて待たせない
  retry: false,
});

/** ログイン中の人が読んだデータ。ログイン中の人が変わったら、次の人に見えないように捨てる。 */
const readData = {
  predicate: ({ queryKey }: Query) =>
    queryKey[0] !== loggedInUserOptions.queryKey[0],
};

/** だれがログインしているかを読み直す。前の人のデータは捨てる。 */
export async function updateLoggedInUser(queryClient: QueryClient) {
  // 開いている画面のデータは、次の人のものを読み直す。API の返事は待たない
  void queryClient.resetQueries(readData);
  await queryClient.invalidateQueries({
    queryKey: loggedInUserOptions.queryKey,
  });
}

/** ログインしていない状態にする。 */
export function forgetLoggedInUser(queryClient: QueryClient) {
  queryClient.removeQueries(readData);
  queryClient.setQueryData(loggedInUserOptions.queryKey, null);
}
