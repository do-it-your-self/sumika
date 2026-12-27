import type {
  CategoryDetail,
  Fee,
  PropertyInformation,
  PropertyOverview,
  Station,
} from "../api";
import {
  readBasics,
  readNumber,
  readOptionalNumber,
} from "../property-registration/property-form";

/** 何か月分かの数字。全角も受け付ける */
export const MONTHS = "[0-9０-９]{1,2}([.．][0-9０-９])?";

/** 1 から 999 までの数字の欄に付ける、確かめ方 */
export const POSITIVE_WHOLE = {
  pattern: "[0０]*[1-9１-９][0-9０-９]{0,2}",
  title: "1 から 999 までの数字で入れてください",
};

/** フォームに入力された、物件の情報。カテゴリーは、入力欄ではなくダイアログで選ぶ。 */
export function readInformation(
  form: FormData,
  categories: CategoryDetail[],
): PropertyInformation {
  return {
    ...readBasics(form),
    overview: readOverview(form),
    category_ids: categories.map(({ id }) => id),
  };
}

/** 保存する前に分かる、項目どうしの食い違い。無ければ undefined。 */
export function findConflict({
  floor,
  building_floors,
}: PropertyOverview): string | undefined {
  if (floor && building_floors && floor > building_floors) {
    return "部屋の階が、建物の階数より上になっています";
  }
  return undefined;
}

// 項目を増やしたときに、読み忘れると型のエラーになるようにする
function readOverview(form: FormData): Required<PropertyOverview> {
  const text = (name: string) => String(form.get(name) ?? "").trim() || null;
  const number = (name: string) =>
    readOptionalNumber(String(form.get(name) ?? ""));
  // 選択欄には、API の型にある値だけを並べてある
  const choice = <Name extends keyof PropertyOverview>(name: Name) =>
    text(name) as NonNullable<PropertyOverview[Name]> | null;
  const choices = <Name extends keyof PropertyOverview>(name: Name) =>
    form.getAll(name) as NonNullable<PropertyOverview[Name]>;

  return {
    stations: readStations(form),
    management_fee_yen: readFee(form, "management_fee_yen")?.amount ?? null,
    deposit: readFee(form, "deposit"),
    key_money: readFee(form, "key_money"),
    guarantee_deposit: readFee(form, "guarantee_deposit"),
    renewal_fee: readFee(form, "renewal_fee"),
    fire_insurance: text("fire_insurance"),
    guarantor_company: text("guarantor_company"),
    other_costs: text("other_costs"),
    building_type: choice("building_type"),
    structure: choice("structure"),
    building_floors: number("building_floors"),
    floor: number("floor"),
    built_month: text("built_month"),
    direction: choice("direction"),
    total_units: number("total_units"),
    parking: text("parking"),
    move_in: choice("move_in"),
    move_in_on: text("move_in_on"),
    transaction_role: choice("transaction_role"),
    contract_type: choice("contract_type"),
    contract_period: text("contract_period"),
    conditions: choices("conditions"),
    equipment: choices("equipment"),
  };
}

function readFee(form: FormData, name: string): Fee | null {
  const unit = form.get(`${name}-unit`);
  if (unit === "none") return { unit: "yen", amount: 0 };
  if (unit !== "months" && unit !== "yen") return null;
  return { unit, amount: readNumber(String(form.get(`${name}-amount`))) };
}

/** 同じ名前の欄が、駅の数だけ、上から順に並んでいる。 */
function readStations(form: FormData): Station[] {
  const lines = form.getAll("line").map(String);
  const minutes = form.getAll("walkMinutes").map(String);
  return form.getAll("stationName").map((name, index) => ({
    line: lines[index].trim() || null,
    name: String(name).trim(),
    walk_minutes: readOptionalNumber(minutes[index]),
  }));
}
