import { type QueryClient, queryOptions } from "@tanstack/react-query";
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

/** ログインしていない状態にする。次の人に見えないように、前の人が読んだデータも捨てる。 */
export function forgetLoggedInUser(queryClient: QueryClient) {
  const { queryKey } = loggedInUserOptions;
  queryClient.removeQueries({
    predicate: (query) => query.queryKey[0] !== queryKey[0],
  });
  queryClient.setQueryData(queryKey, null);
}
