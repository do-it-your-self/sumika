import type { ReactNode } from "react";

/** ペンで囲む道具の案内。ツールバーの上に出し、下の所にも線を引けるように、操作は通す。 */
export function CircleGuide({ children }: { children: ReactNode }) {
  return (
    <p className="pointer-events-none absolute inset-x-0 bottom-24 mx-auto w-max rounded-full bg-panel px-4 text-sm leading-10 shadow-md motion-safe:animate-emerge">
      {children}
    </p>
  );
}
