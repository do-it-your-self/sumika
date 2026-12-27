import { useState } from "react";
import { restart, startOnFreePort, startOnMainPort, stop } from "./launcher";
import { ServerItem } from "./ServerItem";
import { useBranches } from "./use-branches";
import { useServers } from "./use-servers";

export function App() {
  const { branches, refresh, isRefreshing, error: branchError } = useBranches();
  const { servers, operate, isOperating, error: serverError } = useServers();
  const [choice, setChoice] = useState("main");
  // 選んだあとで、GitHub から消えたブランチもある
  const branch = branches.find((name) => name === choice) ?? "main";
  const isRunning = servers.some((server) => server.branch === branch);
  const onMainPort = servers.find(
    (server) => server.isOnMainPort && server.branch !== branch,
  );

  return (
    <main className="flex h-dvh flex-col gap-4 p-4 text-sm">
      <div className="flex items-end gap-2">
        <label className="grid flex-1 gap-2 text-white/70">
          ブランチ
          <select
            value={branch}
            onChange={(event) => setChoice(event.target.value)}
            className="h-10 w-full rounded-lg border-field border-r-12 bg-field pl-3 text-white"
          >
            {branches.map((name) => (
              <option key={name}>{name}</option>
            ))}
          </select>
        </label>
        <button
          type="button"
          title="GitHub のブランチを取り込む"
          disabled={isRefreshing}
          onClick={refresh}
          className="h-10 rounded-lg bg-field px-4 disabled:opacity-60"
        >
          更新
        </button>
      </div>
      <div className="grid grid-cols-2 gap-2">
        <button
          type="button"
          disabled={isOperating || isRunning}
          onClick={() => operate(() => startOnFreePort(branch))}
          className="h-10 rounded-lg bg-accent font-bold text-background disabled:opacity-60"
        >
          空いているポートで起動
        </button>
        <button
          type="button"
          title={onMainPort && `${onMainPort.branch} を止めてから起動する`}
          disabled={isOperating || !onMainPort}
          onClick={() => operate(() => startOnMainPort(branch))}
          className="h-10 rounded-lg bg-field disabled:opacity-60"
        >
          main のポートを閉じて起動
        </button>
      </div>
      <ErrorText message={branchError} />
      <ErrorText message={serverError} />
      <ul className="grid min-h-0 flex-1 content-start gap-2 overflow-y-auto">
        {servers.map((server) => (
          <ServerItem
            key={server.process}
            server={server}
            isOperating={isOperating}
            onRestart={() => operate(() => restart(server.branch))}
            onStop={() => operate(() => stop(server.branch))}
          />
        ))}
      </ul>
    </main>
  );
}

function ErrorText({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p
      role="alert"
      className="max-h-20 overflow-y-auto wrap-anywhere whitespace-pre-wrap text-red-300"
    >
      {message}
    </p>
  );
}
