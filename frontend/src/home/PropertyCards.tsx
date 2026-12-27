import { Heart } from "lucide-react";
import { Link } from "react-router";
import type { PropertyDetail } from "../api";
import { CategoryBadges } from "../properties/CategoryBadges";
import { DealTypeBadge } from "../properties/DealTypeBadge";
import { describePrice } from "../properties/describe-property";
import { PropertyCardFrames } from "../properties/PropertyFrames";
import { PropertyThumbnail } from "../property-images/PropertyThumbnail";

/** 掲載中の物件のカード。押すと、その物件の詳細画面を開く。 */
export function PropertyCards({
  properties,
}: {
  properties: PropertyDetail[];
}) {
  if (properties.length === 0) {
    return (
      <>
        {/* 見た目は枠組みだけにして、読み上げでは、物件が無いことを伝える */}
        <p className="sr-only">掲載中の物件はまだありません</p>
        <PropertyCardFrames />
      </>
    );
  }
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
      to={`/properties/${property.id}`}
      className="wrap-anywhere flex h-full flex-col overflow-hidden rounded-3xl border border-line bg-white hover:border-wood"
    >
      <div className="relative grid h-44 shrink-0 place-content-center bg-line/40">
        <PropertyThumbnail property={property} />
      </div>
      <div className="grid gap-1 p-4 text-sm">
        <div className="flex flex-wrap items-baseline justify-between gap-x-4">
          <h2 className="font-bold text-base">{property.name}</h2>
          <p className="flex flex-wrap items-baseline gap-x-2 font-bold text-base text-wood">
            <DealTypeBadge dealType={property.deal_type} />
            <span>{describePrice(property)}</span>
          </p>
        </div>
        <p className="text-ink/70">{property.address}</p>
        <p className="mt-1 flex flex-wrap gap-x-4 text-ink/70">
          <span>{property.layout}</span>
          <span>{property.floor_area_m2} ㎡</span>
        </p>
        <CategoryBadges categories={property.categories} />
      </div>
    </Link>
  );
}
