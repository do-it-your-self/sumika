import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { getHealthOptions } from "../api/@tanstack/react-query.gen";
import { LoginStatus } from "../authentication/LoginStatus";
import { loggedInUserOptions } from "../authentication/logged-in-user";

export function HomePage() {
  const health = useQuery(getHealthOptions());
  const { data: user } = useQuery(loggedInUserOptions);

  return (
    <main className="mx-auto max-w-xl p-8">
      <h1 className="font-bold text-2xl">sumika</h1>
      <p className="mt-4">API と DB：{describeHealth(health)}</p>
      {user && (
        <Link
          to="/viewing"
          className="my-6 inline-block rounded-lg bg-accent px-5 py-3 font-bold text-background"
        >
          家の中を歩く
        </Link>
      )}
      <LoginStatus />
    </main>
  );
}

function describeHealth(health: { isPending: boolean; isError: boolean }) {
  if (health.isPending) return "確認中";
  if (health.isError) return "つながっていません";
  return "つながっています";
}
