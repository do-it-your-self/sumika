import { useQuery } from "@tanstack/react-query";
import {
  getHealthOptions,
  listListedPropertiesOptions,
} from "../api/@tanstack/react-query.gen";
import { LoginStatus } from "../authentication/LoginStatus";
import { loggedInUserOptions } from "../authentication/logged-in-user";
import { PropertyList } from "../properties/PropertyList";
import { PropertyListFailure } from "../properties/PropertyListFailure";

export function HomePage() {
  const health = useQuery(getHealthOptions());
  const { data: user } = useQuery(loggedInUserOptions);

  return (
    <main className="mx-auto max-w-xl p-8">
      <h1 className="font-bold text-2xl">sumika</h1>
      <p className="mt-4">API と DB：{describeHealth(health)}</p>
      <LoginStatus />
      {user && <ListedProperties />}
    </main>
  );
}

/** 掲載中の物件の一覧。ログインした人だけが読める。 */
function ListedProperties() {
  const properties = useQuery(listListedPropertiesOptions());

  return (
    <div className="mt-6">
      {properties.isError && <PropertyListFailure />}
      {properties.isSuccess && (
        <PropertyList
          properties={properties.data}
          emptyMessage="掲載中の物件はまだありません"
        />
      )}
    </div>
  );
}

function describeHealth(health: { isPending: boolean; isError: boolean }) {
  if (health.isPending) return "確認中";
  if (health.isError) return "つながっていません";
  return "つながっています";
}
