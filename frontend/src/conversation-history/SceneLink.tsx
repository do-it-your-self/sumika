import { MapPin } from "lucide-react";
import type { ReactNode } from "react";
import { Link, type LinkProps } from "react-router";

interface SceneLinkProps {
  to: string;
  state?: LinkProps["state"];
  children: ReactNode;
}

/** 会話に出てきた場面から、内見を始めるリンク。 */
export function SceneLink({ to, state, children }: SceneLinkProps) {
  return (
    <Link
      to={to}
      state={state}
      className="flex w-fit items-center gap-1 rounded-lg bg-field px-2.5 py-1.5 text-accent"
    >
      <MapPin aria-hidden="true" className="size-4 shrink-0" />
      {children}
    </Link>
  );
}
