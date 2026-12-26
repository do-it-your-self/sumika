import { Link } from "react-router";
import type { PropertyDetail } from "../api";
import { SETTINGS } from "../property-settings/settings";
import { RETURN_TO_COMPANY } from "../viewing/list-to-return";
import { describeHidden, describePrice } from "./describe-property";
import { PropertyRowFrames } from "./PropertyFrames";

interface PropertyListProps {
  properties: PropertyDetail[];
}

/** 会社の物件の一覧。物件ごとに、内見と設定を開くリンクを並べる。 */
export function PropertyList({ properties }: PropertyListProps) {
  if (properties.length === 0) {
    return (
      <>
        {/* 見た目は枠組みだけにして、読み上げでは、物件が無いことを伝える */}
        <p className="sr-only">登録した物件はまだありません</p>
        <PropertyRowFrames />
      </>
    );
  }
  return (
    <ul className="grid gap-4">
      {properties.map((property) => (
        <PropertyRow key={property.id} property={property} />
      ))}
    </ul>
  );
}

function PropertyRow({ property }: { property: PropertyDetail }) {
  const hidden = describeHidden(property);

  return (
    <li className="wrap-anywhere overflow-hidden rounded-3xl border border-line bg-panel text-sm">
      <Link
        to={`/properties/${property.id}/viewing`}
        state={RETURN_TO_COMPANY}
        className="grid gap-1 px-5 pt-4 pb-2 hover:bg-background"
      >
        <div className="flex flex-wrap items-baseline justify-between gap-x-4">
          <h2 className="font-bold text-base">
            {property.name}
            {hidden && (
              <span className="ml-3 inline-block rounded-full bg-foreground px-3 font-normal text-background text-xs leading-6">
                {hidden}
              </span>
            )}
          </h2>
          <p className="font-bold text-accent text-base">
            {describePrice(property)}
          </p>
        </div>
        <p className="text-foreground/70">{property.address}</p>
        <div className="flex flex-wrap items-center justify-between gap-x-4">
          <p className="flex flex-wrap gap-x-4 text-foreground/70">
            <span>{property.layout}</span>
            <span>{property.floor_area_m2} ㎡</span>
          </p>
          <span className="leading-8 underline">内見する</span>
        </div>
      </Link>
      <nav
        aria-label={`${property.name} の設定`}
        className="flex flex-wrap gap-2 px-5 pt-2 pb-4"
      >
        {SETTINGS.map(({ address, name }) => (
          <Link
            key={address}
            to={`/company/properties/${property.id}/${address}`}
            className="rounded-full border border-line px-4 leading-9 hover:border-accent"
          >
            {name}
          </Link>
        ))}
      </nav>
    </li>
  );
}
