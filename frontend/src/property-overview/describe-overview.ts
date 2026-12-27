import type { Fee, PropertyDetail, PropertyOverview, Station } from "../api";
import { formatYen } from "../properties/describe-property";
import { EQUIPMENT_GROUPS } from "./equipment";
import {
  BUILDING_TYPES,
  CONDITIONS,
  CONTRACT_TYPES,
  DIRECTIONS,
  MOVE_IN,
  STRUCTURES,
  transactionRoles,
} from "./labels";

/** 見出しと値の 1 組。値が 2 つ以上あれば、縦に並べる。 */
export interface OverviewItem {
  label: string;
  values: string[];
}

export interface OverviewTab {
  /** URL に入れる名前 */
  key: string;
  name: string;
  /** 横に並べる列 */
  columns: OverviewItem[][];
}

/** 大きく出す 4 つの情報。入っていないものは除く。 */
export function listHighlights(
  overview: PropertyOverview,
  now = new Date(),
): { label: string; value: string }[] {
  const items = [];
  const nearest = findNearestStation(overview.stations ?? []);
  if (nearest) {
    items.push({
      label: `${nameStation(nearest)}から`,
      value: `徒歩 ${nearest.walk_minutes} 分`,
    });
  }
  const age = describeBuildingAge(overview.built_month, now);
  if (age) items.push({ label: "築年数", value: age });
  if (overview.floor) {
    items.push({ label: "階", value: `${overview.floor} 階` });
  }
  if (overview.direction) {
    items.push({ label: "向き", value: DIRECTIONS[overview.direction] });
  }
  return items;
}

/** 切り替えて見せる、残りの情報。入っていない項目と、中身が 1 つも無い分けは除く。 */
export function listTabs({
  overview,
  deal_type,
}: Pick<PropertyDetail, "overview" | "deal_type">): OverviewTab[] {
  const tabs = [
    {
      key: "costs",
      name: "費用と契約",
      columns: [listCosts(overview), listContract(overview, deal_type)],
    },
    {
      key: "building",
      name: "交通と建物",
      columns: [listStations(overview), listBuilding(overview)],
    },
    { key: "equipment", name: "設備", columns: [listEquipment(overview)] },
  ];
  return tabs
    .map((tab) => ({
      ...tab,
      columns: tab.columns
        .map((items) => items.filter(({ values }) => values.length > 0))
        .filter((items) => items.length > 0),
    }))
    .filter(({ columns }) => columns.length > 0);
}

/** 築年月から今日までの年数。まだ建っていなければ undefined。 */
export function describeBuildingAge(
  builtMonth: string | null | undefined,
  now: Date,
): string | undefined {
  if (!builtMonth) return undefined;
  const [year, month] = builtMonth.split("-").map(Number);
  const months = (now.getFullYear() - year) * 12 + now.getMonth() + 1 - month;
  if (months < 0) return undefined;
  if (months < 12) return "1 年未満";
  return `${Math.floor(months / 12)} 年`;
}

export function describeFee({ unit, amount }: Fee): string {
  if (amount === 0) return "なし";
  if (unit === "months") return `${amount} か月`;
  return formatYen(amount);
}

function listCosts(overview: PropertyOverview): OverviewItem[] {
  const fee = (value?: Fee | null) => {
    if (!value) return [];
    return [describeFee(value)];
  };
  const management: string[] = [];
  if (typeof overview.management_fee_yen === "number") {
    const amount = overview.management_fee_yen;
    management.push(describeFee({ unit: "yen", amount }));
  }
  return [
    { label: "管理費・共益費", values: management },
    { label: "敷金", values: fee(overview.deposit) },
    { label: "礼金", values: fee(overview.key_money) },
    { label: "保証金", values: fee(overview.guarantee_deposit) },
    { label: "保証会社", values: present(overview.guarantor_company) },
    { label: "火災保険", values: present(overview.fire_insurance) },
    { label: "更新料", values: fee(overview.renewal_fee) },
    { label: "ほかの諸費用", values: present(overview.other_costs) },
  ];
}

function listContract(
  overview: PropertyOverview,
  dealType: string,
): OverviewItem[] {
  const { contract_type, contract_period, transaction_role } = overview;
  let contractLabel = "契約の期間";
  const contract = present(contract_period);
  if (contract_type) {
    contractLabel = "契約の種類";
    contract.unshift(CONTRACT_TYPES[contract_type]);
  }
  const role: string[] = [];
  if (transaction_role) role.push(transactionRoles(dealType)[transaction_role]);
  const chosen = new Set<string>(overview.conditions);
  const conditions = Object.entries(CONDITIONS)
    .filter(([value]) => chosen.has(value))
    .map(([, label]) => label);
  return [
    { label: "入居", values: present(describeMoveIn(overview)) },
    { label: contractLabel, values: joinAsOne(contract, " ") },
    { label: "条件", values: joinAsOne(conditions, "、") },
    { label: "取引態様", values: role },
  ];
}

function listStations({ stations = [] }: PropertyOverview): OverviewItem[] {
  const lines = stations.map((station) => {
    const parts = [...present(station.line), nameStation(station)];
    if (station.walk_minutes) parts.push(`徒歩 ${station.walk_minutes} 分`);
    return parts.join(" ");
  });
  return [{ label: "交通", values: lines }];
}

/** 部屋の階と向きは、大きく出しているので入れない。 */
function listBuilding(overview: PropertyOverview): OverviewItem[] {
  const { building_type, structure, building_floors, built_month } = overview;
  const type: string[] = [];
  if (building_type) type.push(BUILDING_TYPES[building_type]);
  const structures: string[] = [];
  if (structure) structures.push(STRUCTURES[structure]);
  const floors: string[] = [];
  if (building_floors) floors.push(`${building_floors} 階建て`);
  const built: string[] = [];
  if (built_month) {
    const [year, month] = built_month.split("-").map(Number);
    built.push(`${year} 年 ${month} 月`);
  }
  const units: string[] = [];
  if (overview.total_units) {
    units.push(`${overview.total_units.toLocaleString("ja-JP")} 戸`);
  }
  return [
    { label: "種別", values: type },
    { label: "構造", values: structures },
    { label: "建物の階数", values: floors },
    { label: "築年月", values: built },
    { label: "総戸数", values: units },
    { label: "駐車場", values: present(overview.parking) },
  ];
}

function listEquipment({ equipment = [] }: PropertyOverview): OverviewItem[] {
  return EQUIPMENT_GROUPS.map(({ name, choices }) => ({
    label: name,
    values: joinAsOne(
      choices
        .filter(({ value }) => equipment.includes(value))
        .map(({ label }) => label),
      "、",
    ),
  }));
}

function describeMoveIn({ move_in, move_in_on }: PropertyOverview) {
  if (!move_in) return undefined;
  if (move_in === "scheduled" && move_in_on) {
    const [year, month, day] = move_in_on.split("-").map(Number);
    return `${year} 年 ${month} 月 ${day} 日から`;
  }
  return MOVE_IN[move_in];
}

/** 歩く時間がいちばん短い駅。時間が入っている駅だけから選ぶ。 */
function findNearestStation(stations: Station[]): Station | undefined {
  return stations
    .filter(({ walk_minutes }) => walk_minutes)
    .sort((a, b) => Number(a.walk_minutes) - Number(b.walk_minutes))[0];
}

/** 「駅」を付けて入れても、付けずに入れても、同じ書き方にする。 */
function nameStation({ name }: Station): string {
  return `${name.replace(/駅$/, "")}駅`;
}

function present(text: string | null | undefined): string[] {
  if (!text) return [];
  return [text];
}

function joinAsOne(texts: string[], separator: string): string[] {
  return present(texts.join(separator));
}
