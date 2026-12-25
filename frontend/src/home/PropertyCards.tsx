import { Heart, Info } from "lucide-react";
import { Link } from "react-router";
import type { PropertyDetail } from "../api";
import { describePrice } from "../properties/describe-property";

/** 掲載中の物件のカード。押すと、その物件の内見を始める。 */
export function PropertyCards({
  properties,
}: {
  properties: PropertyDetail[];
}) {
  if (properties.length === 0) return <p>掲載中の物件はまだありません</p>;
  return (
    <ul className="grid gap-6 sm:grid-cols-2">
      {properties.map((property) => (
        <li key={property.id} className="relative">
          <PropertyCard property={property} />
          {/* お気に入りはまだ使えないので、見た目だけ */}
          <span
            aria-hidden="true"
            title="お気に入り（準備中）"
            className="absolute top-3 right-3 grid size-9 place-items-center rounded-full border border-line bg-white"
          >
            <Heart className="size-4" />
          </span>
        </li>
      ))}
    </ul>
  );
}

function PropertyCard({ property }: { property: PropertyDetail }) {
  return (
    <Link
      to={`/properties/${property.id}/viewing`}
      className="wrap-anywhere flex h-full flex-col overflow-hidden rounded-3xl border border-line bg-white hover:border-wood"
    >
      <div className="relative grid h-44 shrink-0 place-content-center justify-items-center gap-2 bg-line/40 text-ink/70 text-sm">
        <Info aria-hidden="true" className="size-8" />
        画像はありません
        <span
          aria-hidden="true"
          className="absolute top-3 left-3 rounded-full border border-line bg-white px-2 text-wood text-xs leading-6"
        >
          3DGS
        </span>
      </div>
      <div className="grid gap-1 p-4 text-sm">
        <div className="flex flex-wrap items-baseline justify-between gap-x-4">
          <h2 className="font-bold text-base">{property.name}</h2>
          <p className="font-bold text-base text-wood">
            {describePrice(property)}
          </p>
        </div>
        <p className="text-ink/70">{property.address}</p>
        <p className="mt-1 flex flex-wrap gap-x-4 text-ink/70">
          <span>{property.layout}</span>
          <span>{property.floor_area_m2} ㎡</span>
        </p>
      </div>
    </Link>
  );
}
