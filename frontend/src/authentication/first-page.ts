import type { LoggedInUser } from "./cognito";

/** ログインした人が最初に見る画面。会社は自分の物件、ほかの人は掲載中の物件の一覧がある。 */
export function firstPageOf({ isCompany }: LoggedInUser) {
  if (isCompany) return "/company";
  return "/";
}
