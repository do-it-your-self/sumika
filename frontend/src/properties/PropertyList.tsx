import { Link } from "react-router";
import type { PropertyDetail } from "../api";
import { SETTINGS } from "../property-settings/settings";
import { RETURN_TO_COMPANY } from "../viewing/list-to-return";
import { describePrice } from "./describe-property";
import { PropertyRowFrames } from "./PropertyFrames";
import { PublicationSwitch } from "./PublicationSwitch";
import { ThumbnailPicker } from "./ThumbnailPicker";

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
  return (
    <li className="wrap-anywhere grid grid-cols-[minmax(0,1fr)_7rem] overflow-hidden rounded-3xl border border-line bg-panel text-sm sm:grid-cols-[minmax(0,1fr)_11rem]">
      {/* 内見へのリンクを、スイッチを除いた、この枠の全体に広げる */}
      <div className="relative grid gap-1 px-5 pt-4 pb-2 has-[a:hover]:bg-background">
        <div className="flex flex-wrap items-center justify-between gap-x-4">
          <div className="flex min-w-0 flex-wrap items-center gap-x-3">
            <h2 className="font-bold text-base">{property.name}</h2>
            <div className="relative z-10">
              <PublicationSwitch property={property} />
            </div>
          </div>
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
          <Link
            to={`/properties/${property.id}/viewing`}
            state={RETURN_TO_COMPANY}
            aria-label={`${property.name} を内見する`}
            className="leading-8 underline after:absolute after:inset-0"
          >
            内見する
          </Link>
        </div>
      </div>
      <ThumbnailPicker property={property} />
      <nav
        aria-label={`${property.name} の設定`}
        className="col-span-2 flex flex-wrap gap-2 px-5 pt-2 pb-4 sm:col-span-1"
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
