import type { CircledPlace } from "../api";

/** 囲んだ所の呼び名。 */
export function namePlace({ object }: CircledPlace): string {
  return object?.name ?? "囲んだ所";
}
