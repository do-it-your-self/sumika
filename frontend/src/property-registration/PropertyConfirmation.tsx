import { useQuery } from "@tanstack/react-query";
import type { NewProperty } from "../api";
import { listShowableScansOptions } from "../api/@tanstack/react-query.gen";
import { describeTime } from "../describe-time";
import { DealTypeBadge } from "../properties/DealTypeBadge";
import { describePrice } from "../properties/describe-property";

/** 登録する前に、入力の全体を見せる。 */
export function PropertyConfirmation({ property }: { property: NewProperty }) {
  let published = "非公開";
  if (property.published) published = "公開";

  return (
    <dl className="wrap-anywhere grid grid-cols-[7rem_1fr] gap-x-4 gap-y-3 [&_dt]:text-foreground/70">
      <dt>物件名</dt>
      <dd>{property.name}</dd>
      <dt>住所</dt>
      <dd>{property.address}</dd>
      <dt>間取り</dt>
      <dd>{property.layout}</dd>
      <dt>広さ</dt>
      <dd>{property.floor_area_m2} ㎡</dd>
      <dt>価格</dt>
      <dd className="flex flex-wrap items-baseline gap-x-2">
        <DealTypeBadge dealType={property.deal_type} />
        <span>{describePrice(property)}</span>
      </dd>
      <dt>公開</dt>
      <dd>{published}</dd>
      <dt>掲載開始日時</dt>
      <dd>{describeTime(property.listed_at)}</dd>
      <dt>スキャン</dt>
      <dd>
        <ChosenScans scans={property.scans} />
      </dd>
    </dl>
  );
}

function ChosenScans({ scans }: Pick<NewProperty, "scans">) {
  const { data: showable } = useQuery(listShowableScansOptions());

  return (
    <ul className="grid gap-3">
      {scans.map(({ splat_file_id, label, is_default }) => (
        <li key={splat_file_id}>
          <p>{label}</p>
          <p className="text-foreground/70 text-sm">
            {
              showable?.find((scan) => scan.splat_file_id === splat_file_id)
                ?.scan_name
            }
          </p>
          {scans.length > 1 && is_default && (
            <p className="text-foreground/70 text-sm">最初に見せる</p>
          )}
        </li>
      ))}
    </ul>
  );
}
