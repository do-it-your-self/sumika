import { invoke } from "@tauri-apps/api/core";

/** 起動のスクリプトで動いている、1 つのブランチの画面と API */
export interface Server {
  branch: string;
  /** 画面と API の両方につながるようになったか */
  isReady: boolean;
  isOnMainPort: boolean;
  /** この PC で画面を開くアドレス */
  url: string;
  /** 同じ LAN の機器から画面を開くアドレス。LAN につながっていなければ無い */
  lanUrl: string | null;
}

export function listBranches() {
  return invoke<string[]>("list_branches");
}

/** GitHub のブランチを取り込んでから、一覧を返す */
export function fetchBranches() {
  return invoke<string[]>("fetch_branches");
}

export function listServers() {
  return invoke<Server[]>("list_servers");
}

/** 動いているものはそのままにして、空いているポートで起動する */
export function startOnFreePort(branch: string) {
  return invoke<void>("start_on_free_port", { branch });
}

/** main のポートで動いているものを止めて、そのポートで起動する */
export function startOnMainPort(branch: string) {
  return invoke<void>("start_on_main_port", { branch });
}

export function stop(branch: string) {
  return invoke<void>("stop", { branch });
}
