import { useQuery } from "@tanstack/react-query";
import { getHealthOptions } from "../api/@tanstack/react-query.gen";

export function HomePage() {
  const health = useQuery(getHealthOptions());

  return (
    <main className="mx-auto max-w-xl p-8">
      <h1 className="font-bold text-2xl">sumika</h1>
      <p className="mt-4">
        API と DB：
        {health.isPending
          ? "確認中"
          : health.isError
            ? "つながっていません"
            : "つながっています"}
      </p>
    </main>
  );
}
