import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import {
  getCurrentUserOptions,
  listListedPropertiesOptions,
} from "../api/@tanstack/react-query.gen";
import type { LoggedInUser } from "../authentication/cognito";
import { LoginCheckFailure } from "../authentication/LoginCheckFailure";
import { loggedInUserOptions } from "../authentication/logged-in-user";
import { PropertyCards } from "../home/PropertyCards";
import { PropertyCardFrames } from "../properties/PropertyFrames";
import { PropertyListFailure } from "../properties/PropertyListFailure";

/** ホーム画面。ログインしていなければ、ログインするための画面へのリンクを出す。 */
export function HomePage() {
  const { data: user, isPending } = useQuery(loggedInUserOptions);

  if (isPending) return null;
  if (!user) return <LoginLinks />;
  return <ListedProperties user={user} />;
}

function LoginLinks() {
  return (
    <div className="flex items-center gap-6">
      <Link
        to="/login"
        className="rounded-lg bg-wood px-5 py-3 font-bold text-white"
      >
        ログイン
      </Link>
      <Link to="/signup" className="leading-10 underline">
        アカウントを作る
      </Link>
    </div>
  );
}

/** 掲載中の物件の一覧。ログインした人だけが読める。 */
function ListedProperties({ user }: { user: LoggedInUser }) {
  // 会社は一般ユーザーではないので、物件の管理の画面で確かめる
  const currentUser = useQuery({
    ...getCurrentUserOptions(),
    enabled: !user.isCompany,
  });
  const properties = useQuery(listListedPropertiesOptions());

  return (
    <div className="grid gap-4">
      <h1 className="sr-only">物件一覧</h1>
      {currentUser.isError && <LoginCheckFailure />}
      {properties.isPending && <PropertyCardFrames isLoading />}
      {properties.isError && <PropertyListFailure />}
      {properties.isSuccess && <PropertyCards properties={properties.data} />}
    </div>
  );
}
