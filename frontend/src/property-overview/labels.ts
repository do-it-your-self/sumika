import type { PropertyOverview } from "../api";

type Value<Name extends keyof PropertyOverview> = NonNullable<
  PropertyOverview[Name]
>;

export const BUILDING_TYPES: Record<Value<"building_type">, string> = {
  mansion: "マンション",
  apartment: "アパート",
  house: "一戸建て",
};

export const STRUCTURES: Record<Value<"structure">, string> = {
  wood: "木造",
  light_steel: "軽量鉄骨造",
  steel: "鉄骨造",
  rc: "鉄筋コンクリート造（RC）",
  src: "鉄骨鉄筋コンクリート造（SRC）",
  precast_concrete: "プレキャストコンクリート造（PC）",
  alc: "ALC 造",
  concrete_block: "コンクリートブロック造",
};

export const DIRECTIONS: Record<Value<"direction">, string> = {
  north: "北",
  northeast: "北東",
  east: "東",
  southeast: "南東",
  south: "南",
  southwest: "南西",
  west: "西",
  northwest: "北西",
};

export const MOVE_IN: Record<Value<"move_in">, string> = {
  immediate: "すぐに入居できる",
  negotiable: "相談",
  scheduled: "日付を指定",
};

export const CONTRACT_TYPES: Record<Value<"contract_type">, string> = {
  ordinary_lease: "普通借家",
  fixed_term_lease: "定期借家",
};

export const CONDITIONS: Record<Value<"conditions">[number], string> = {
  pets_negotiable: "ペット相談",
  two_people: "二人入居できる",
  children: "子どもと入居できる",
  room_sharing: "ルームシェアできる",
  instruments_negotiable: "楽器相談",
  office_use: "事務所として使える",
  no_guarantor: "保証人なしで契約できる",
  women_only: "女性限定",
};

/** 取引態様。持ち主が自分で契約するときの呼び方は、賃貸と売却で違う。 */
export function transactionRoles(
  dealType: string,
): Record<Value<"transaction_role">, string> {
  let owner = "貸主";
  if (dealType === "sale") owner = "売主";
  return { owner, agent: "代理", broker: "仲介" };
}

/** 選べるものの一覧を、選択欄に渡す形にする。 */
export function toChoices(labels: Record<string, string>) {
  return Object.entries(labels).map(([value, label]) => ({ value, label }));
}
