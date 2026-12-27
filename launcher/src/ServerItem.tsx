import type { Server } from "./launcher";

interface ServerItemProps {
  server: Server;
  /** ほかの起動や停止が終わるのを待っている */
  isOperating: boolean;
  onRestart: () => void;
  onStop: () => void;
}

/** 動いているブランチ 1 つ */
export function ServerItem({
  server,
  isOperating,
  onRestart,
  onStop,
}: ServerItemProps) {
  return (
    <li className="flex items-center gap-2 rounded-lg bg-panel p-3">
      <div className="grid min-w-0 flex-1 gap-0.5">
        <p title={server.branch} className="truncate font-bold">
          {server.branch}
        </p>
        <Status server={server} />
      </div>
      {server.isReady && (
        <a
          href={server.url}
          target="_blank"
          rel="noreferrer"
          className="grid h-10 place-items-center rounded-lg bg-field px-4"
        >
          開く
        </a>
      )}
      <button
        type="button"
        title="同じポートで起動し直す"
        disabled={isOperating}
        onClick={onRestart}
        className="h-10 rounded-lg bg-field px-4 disabled:opacity-60"
      >
        再起動
      </button>
      <button
        type="button"
        disabled={isOperating}
        onClick={onStop}
        className="h-10 rounded-lg bg-field px-4 disabled:opacity-60"
      >
        停止
      </button>
    </li>
  );
}

function Status({ server }: { server: Server }) {
  if (!server.isReady) {
    return <p className="text-white/70">起動しています</p>;
  }
  return (
    <p
      title="同じ LAN のスマートフォンなどで開くアドレス"
      className="truncate text-white/70"
    >
      {server.lanUrl}
    </p>
  );
}
