import { Link } from "react-router";
import type { PropertyDetail } from "../api";
import { PropertyThumbnail } from "../property-images/PropertyThumbnail";
import { CategoryBadges } from "./CategoryBadges";
import { DealTypeBadge } from "./DealTypeBadge";
import { describePrice } from "./describe-property";
import { NewPropertyLink } from "./NewPropertyLink";
import { PublicationSwitch } from "./PublicationSwitch";

interface PropertyListProps {
  properties: PropertyDetail[];
}

/** 会社の物件の一覧。カードを押すと、その物件の詳細画面を開く。末尾から、物件を登録できる。 */
export function PropertyList({ properties }: PropertyListProps) {
  return (
    <>
      {properties.length === 0 && (
        <p className="sr-only">登録した物件はまだありません</p>
      )}
      {/* auto-rows-fr で、登録の枠を、物件のカードと同じ高さにする */}
      <ul className="grid auto-rows-fr gap-4">
        {properties.map((property) => (
          <PropertyRow key={property.id} property={property} />
        ))}
        <li>
          <NewPropertyLink />
        </li>
      </ul>
    </>
  );
}

function PropertyRow({ property }: { property: PropertyDetail }) {
  return (
    <li className="wrap-anywhere relative grid grid-cols-[minmax(0,1fr)_7rem] overflow-hidden rounded-3xl border border-line bg-panel text-sm hover:border-accent sm:grid-cols-[minmax(0,1fr)_11rem]">
      <div className="grid content-start gap-1 px-5 py-4">
        <div className="flex flex-wrap items-center justify-between gap-x-4">
          <div className="flex min-w-0 flex-wrap items-center gap-x-3">
            <h2 className="font-bold text-base">
              {/* リンクを、スイッチを除いた、カードの全体に広げる */}
              <Link
                to={`/company/properties/${property.id}`}
                className="after:absolute after:inset-0 after:z-1 after:rounded-3xl focus-visible:outline-none focus-visible:after:outline-2 focus-visible:after:-outline-offset-2"
              >
                {property.name}
              </Link>
            </h2>
            <div className="relative z-10">
              <PublicationSwitch property={property} />
            </div>
          </div>
          <p className="flex flex-wrap items-baseline gap-x-2 font-bold text-accent text-base">
            <DealTypeBadge dealType={property.deal_type} />
            <span>{describePrice(property)}</span>
          </p>
        </div>
        <p className="text-foreground/70">{property.address}</p>
        <p className="flex flex-wrap gap-x-4 text-foreground/70">
          <span>{property.layout}</span>
          <span>{property.floor_area_m2} ㎡</span>
        </p>
        <CategoryBadges categories={property.categories} />
      </div>
      <div className="relative grid min-h-28 place-content-center bg-line/40">
        <PropertyThumbnail property={property} />
      </div>
    </li>
  );
}
