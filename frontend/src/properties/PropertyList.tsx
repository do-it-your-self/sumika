import { Link } from "react-router";
import type { PropertyDetail } from "../api";
import { describeHidden, describePrice } from "./describe-property";

interface PropertyListProps {
  properties: PropertyDetail[];
  /** 物件が 1 つも無いときに出す文 */
  emptyMessage: string;
  /** 会社が、自分の物件の歩ける範囲、部屋、資料、防犯の指摘を開くリンクも出す */
  linksToSettings?: boolean;
}

/** 物件の一覧。行を押すと、その物件の内見を始める。 */
export function PropertyList({
  properties,
  emptyMessage,
  linksToSettings = false,
}: PropertyListProps) {
  if (properties.length === 0) return <p>{emptyMessage}</p>;
  return (
    <ul className="grid gap-3">
      {properties.map((property) => (
        <li key={property.id} className="flex flex-wrap gap-2 sm:flex-nowrap">
          <PropertyRow property={property} />
          {linksToSettings && (
            <>
              <SettingLink to={`/company/properties/${property.id}/walk-area`}>
                歩ける範囲
              </SettingLink>
              <SettingLink to={`/company/properties/${property.id}/rooms`}>
                部屋
              </SettingLink>
              <SettingLink to={`/company/properties/${property.id}/documents`}>
                資料
              </SettingLink>
              <SettingLink to={`/company/properties/${property.id}/security`}>
                防犯
              </SettingLink>
            </>
          )}
        </li>
      ))}
    </ul>
  );
}

function SettingLink({ to, children }: { to: string; children: string }) {
  return (
    <Link
      to={to}
      className="flex shrink-0 items-center rounded-lg bg-field px-4 py-3 underline"
    >
      {children}
    </Link>
  );
}

function PropertyRow({ property }: { property: PropertyDetail }) {
  const hidden = describeHidden(property);

  return (
    <Link
      to={`/properties/${property.id}/viewing`}
      className="wrap-anywhere grid min-w-0 flex-1 basis-full gap-x-6 gap-y-2 rounded-lg bg-field px-5 py-4 sm:grid-cols-[1fr_auto]"
    >
      <div className="grid gap-1">
        <h2 className="font-bold">{property.name}</h2>
        <p className="text-sm text-white/70">{property.address}</p>
      </div>
      <div className="grid gap-1 sm:justify-items-end">
        <p>{describePrice(property)}</p>
        <p className="flex flex-wrap gap-x-4 text-sm text-white/70">
          <span>{property.layout}</span>
          <span>{property.floor_area_m2} ㎡</span>
        </p>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 sm:col-span-2">
        <span className="underline">内見する</span>
        {hidden && (
          <span className="rounded-full bg-white/10 px-3 py-1 text-sm">
            {hidden}
          </span>
        )}
      </div>
    </Link>
  );
}
