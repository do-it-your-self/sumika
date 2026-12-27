import { Link, useSearchParams } from "react-router";
import type { PropertyDetail } from "../api";
import {
  listHighlights,
  listTabs,
  type OverviewItem,
} from "./describe-overview";

/** 物件の詳細画面の、内見への入り口の下。4 つの情報を大きく出し、残りを切り替えて見せる。 */
export function PropertyOverviewSection({
  property,
}: {
  property: PropertyDetail;
}) {
  const highlights = listHighlights(property.overview);

  return (
    <div className="wrap-anywhere mx-auto grid w-full max-w-5xl gap-8 pt-2">
      {highlights.length > 0 && (
        <dl className="grid grid-cols-2 gap-x-4 gap-y-6 sm:grid-cols-4">
          {highlights.map(({ label, value }) => (
            <div key={label}>
              <dt className="text-foreground/70">{label}</dt>
              <dd className="font-bold text-2xl">{value}</dd>
            </div>
          ))}
        </dl>
      )}
      <OverviewTabs property={property} />
    </div>
  );
}

function OverviewTabs({ property }: { property: PropertyDetail }) {
  const [search] = useSearchParams();
  const tabs = listTabs(property);
  if (tabs.length === 0) return null;
  const shown = tabs.find(({ key }) => key === search.get("info")) ?? tabs[0];

  return (
    <section aria-label="物件の情報" className="grid gap-5">
      <nav
        aria-label="物件の情報の切り替え"
        className="flex divide-x divide-line justify-self-stretch border border-line bg-panel text-center sm:justify-self-start"
      >
        {tabs.map(({ key, name }) => (
          <Link
            key={key}
            to={`?info=${key}`}
            // 戻る操作で、切り替えた回数だけ戻らなくて済むようにする
            replace
            aria-current={key === shown.key}
            className="flex-auto px-2 leading-11 hover:bg-field aria-[current=true]:bg-accent aria-[current=true]:text-background sm:px-8"
          >
            {name}
          </Link>
        ))}
      </nav>
      <div
        className="grid items-start gap-x-12 gap-y-4 data-[columns='2']:md:grid-cols-2"
        data-columns={shown.columns.length}
      >
        {shown.columns.map((items) => (
          <ItemList key={items[0].label} items={items} />
        ))}
      </div>
    </section>
  );
}

function ItemList({ items }: { items: OverviewItem[] }) {
  return (
    <dl className="grid grid-cols-[7.5rem_1fr] gap-x-4 gap-y-4">
      {items.map(({ label, values }) => (
        <div key={label} className="col-span-2 grid grid-cols-subgrid">
          <dt className="text-foreground/70">{label}</dt>
          <dd className="grid gap-1 whitespace-pre-line">
            {values.map((value) => (
              <p key={value}>{value}</p>
            ))}
          </dd>
        </div>
      ))}
    </dl>
  );
}
