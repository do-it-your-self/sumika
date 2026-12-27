import type { ReactNode } from "react";
import type { PropertyDetail } from "../api";
import { describeTime } from "../describe-time";

/** 物件の情報の上の行。左に操作のボタン、その横に、いつの情報かを出す。 */
export function InformationHeader({
  property,
  children,
}: {
  property: PropertyDetail;
  children: ReactNode;
}) {
  const times = [
    { label: "最終変更日時", time: property.updated_at },
    { label: "登録日時", time: property.created_at },
  ];

  return (
    <div className="mx-auto flex w-full max-w-5xl flex-wrap items-center gap-x-6 gap-y-2">
      {children}
      <dl className="flex flex-wrap gap-x-6 text-foreground/70 text-sm">
        {times.map(({ label, time }) => (
          <div key={label} className="flex gap-2">
            <dt>{label}</dt>
            <dd>{describeRecorded(time)}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function describeRecorded(time: string | null) {
  // 日時を記録し始める前に登録した物件
  if (!time) return "記録がありません";
  return describeTime(time);
}
