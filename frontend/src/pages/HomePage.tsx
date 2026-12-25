import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import {
  getCurrentUserOptions,
  listListedPropertiesOptions,
} from "../api/@tanstack/react-query.gen";
import type { LoggedInUser } from "../authentication/cognito";
import { LoginCheckFailure } from "../authentication/LoginCheckFailure";
import { loggedInUserOptions } from "../authentication/logged-in-user";
import { HomeHeader } from "../home/HomeHeader";
import { HomeMenu } from "../home/HomeMenu";
import { PropertyCards } from "../home/PropertyCards";
import { PropertyListFailure } from "../properties/PropertyListFailure";

/** ホーム画面。ログインしていなければ、ログインするための画面へのリンクを出す。 */
export function HomePage() {
  const { data: user, isPending } = useQuery(loggedInUserOptions);

  return (
    // data-light は、画面の外側の色も明るくする印（index.html）。
    // 知らせの赤は、暗い画面に合わせてあるので、ここでは濃くする
    <div
      data-light
      className="flex min-h-dvh flex-col bg-paper text-ink [&_[role=alert]]:text-red-700"
    >
      <HomeHeader user={user} />
      {user && <ListedProperties user={user} />}
      {!user && !isPending && <LoginLinks />}
    </div>
  );
}

function LoginLinks() {
  return (
    <main className="flex items-center gap-6 px-4 py-8 sm:px-6">
      <Link
        to="/login"
        className="rounded-lg bg-wood px-5 py-3 font-bold text-white"
      >
        ログイン
      </Link>
      <Link to="/signup" className="leading-10 underline">
        アカウントを作る
      </Link>
    </main>
  );
}

/** 掲載中の物件の一覧。ログインした人だけが読める。 */
function ListedProperties({ user }: { user: LoggedInUser }) {
  // 会社は一般ユーザーではないので、会社の管理画面で確かめる
  const currentUser = useQuery({
    ...getCurrentUserOptions(),
    enabled: !user.isCompany,
  });
  const properties = useQuery(listListedPropertiesOptions());

  return (
    <div className="flex flex-1 flex-col lg:flex-row">
      <HomeMenu isCompany={user.isCompany} />
      <main className="grid min-w-0 flex-1 content-start gap-4 p-4 sm:p-6">
        {currentUser.isError && <LoginCheckFailure />}
        {properties.isError && <PropertyListFailure />}
        {properties.isSuccess && <PropertyCards properties={properties.data} />}
      </main>
    </div>
  );
}
