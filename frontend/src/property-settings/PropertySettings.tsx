import { useEffect, useRef } from "react";
import { NavLink, Outlet, useLocation, useParams } from "react-router";
import { useHasSecurityNotes } from "../security-notes/use-security-notes";
import { SETTINGS } from "./settings";

/** 物件の設定。セグメントコントロールで選んだものを、その下に出す。 */
export function PropertySettings({ address }: { address: string }) {
  const { pathname, state } = useLocation();
  const isOpen = pathname.replace(/\/$/, "") !== address;
  const hasSecurityNotes = useHasSecurityNotes(Number(useParams().propertyId));
  const settings = SETTINGS.filter(
    (setting) => setting.address !== "security" || hasSecurityNotes,
  );
  const switchRef = useRef<HTMLDivElement>(null);

  // 図に描く場所を広く取れるように、設定を開いたら、切り替える所を画面の一番上まで送る。
  // 物件を開いた直後は、画像と名前が見えるように、送らない
  // biome-ignore lint/correctness/useExhaustiveDependencies: 別の設定に切り替えたときも送る
  useEffect(() => {
    if (isOpen && !state?.openedByDefault) switchRef.current?.scrollIntoView();
  }, [isOpen, pathname]);

  return (
    <section aria-labelledby="settings-heading">
      <h2
        id="settings-heading"
        className="mx-auto mb-3 max-w-5xl font-bold text-xl"
      >
        設定
      </h2>
      <div
        ref={switchRef}
        data-open={isOpen}
        // 中身が短くても、一番上まで送れる高さを空ける
        className="scroll-mt-4 data-[open=true]:min-h-dvh"
      >
        <nav
          aria-label="物件の設定"
          className="mx-auto flex max-w-5xl flex-wrap rounded-3xl bg-field p-1 text-center text-sm"
        >
          {settings.map(({ address: child, name }) => (
            <NavLink
              key={child}
              to={`${address}/${child}`}
              className="flex-auto rounded-full px-1 leading-9 hover:bg-line/40 aria-[current=page]:bg-panel aria-[current=page]:text-accent aria-[current=page]:shadow-sm"
            >
              {name}
            </NavLink>
          ))}
        </nav>
        <div className="min-w-0 pt-6">
          <Outlet />
        </div>
      </div>
    </section>
  );
}
