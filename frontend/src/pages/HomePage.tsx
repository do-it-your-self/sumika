import { useQuery } from "@tanstack/react-query";
import { getHealthOptions } from "../api/@tanstack/react-query.gen";
import { LoginStatus } from "../authentication/LoginStatus";

export function HomePage() {
  const health = useQuery(getHealthOptions());

  return (
    <main className="mx-auto max-w-xl p-8">
      <h1 className="font-bold text-2xl">sumika</h1>
      <p className="mt-4">API と DB：{describeHealth(health)}</p>
      <LoginStatus />
    </main>
  );
}

function describeHealth(health: { isPending: boolean; isError: boolean }) {
  if (health.isPending) return "確認中";
  if (health.isError) return "つながっていません";
  return "つながっています";
}
