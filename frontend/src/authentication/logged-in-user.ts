import {
  type Query,
  type QueryClient,
  queryOptions,
} from "@tanstack/react-query";
import { getLoggedInUser } from "./cognito";

/** ログイン中の人。ログインしていなければ null。 */
export const loggedInUserOptions = queryOptions({
  queryKey: ["loggedInUser"],
  queryFn: getLoggedInUser,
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

/** ログインが済んだことを、画面に伝える。前の人のログインが残っていて、その人の画面が開いていることもある。 */
export async function updateLoggedInUser(queryClient: QueryClient) {
  // 開いている画面のデータは、次の人のものを読み直す。API を待つ間も、ログインは済んだことにする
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
