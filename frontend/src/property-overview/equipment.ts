import type { PropertyOverview } from "../api";

export type Equipment = NonNullable<PropertyOverview["equipment"]>[number];

/** 設備の分け方。並べる順 */
const GROUPS = [
  "バス・トイレ",
  "キッチン",
  "セキュリティ",
  "収納",
  "冷暖房",
  "通信",
  "共用施設",
] as const;

type Group = (typeof GROUPS)[number];

/** 選べる設備と、その分け方。分けの中では、この順に並べる。足すときは、API の equipment.py にも足す。 */
const EQUIPMENT: Record<Equipment, [Group, string]> = {
  separate_bath: ["バス・トイレ", "バス・トイレ別"],
  bath_reheating: ["バス・トイレ", "追いだき"],
  bathroom_dryer: ["バス・トイレ", "浴室乾燥機"],
  washlet: ["バス・トイレ", "温水洗浄便座"],
  separate_washbasin: ["バス・トイレ", "独立洗面台"],
  indoor_laundry: ["バス・トイレ", "室内の洗濯機置き場"],
  system_kitchen: ["キッチン", "システムキッチン"],
  counter_kitchen: ["キッチン", "カウンターキッチン"],
  gas_stove: ["キッチン", "ガスコンロ"],
  induction_stove: ["キッチン", "IH コンロ"],
  two_burners: ["キッチン", "コンロ 2 口以上"],
  dishwasher: ["キッチン", "食器洗い乾燥機"],
  water_purifier: ["キッチン", "浄水器"],
  auto_lock: ["セキュリティ", "オートロック"],
  video_intercom: ["セキュリティ", "モニター付きインターホン"],
  security_camera: ["セキュリティ", "防犯カメラ"],
  pick_resistant_key: ["セキュリティ", "ディンプルキー"],
  electronic_lock: ["セキュリティ", "電子錠"],
  caretaker: ["セキュリティ", "管理人"],
  walk_in_closet: ["収納", "ウォークインクローゼット"],
  closet: ["収納", "クローゼット"],
  oshiire: ["収納", "押し入れ"],
  shoe_closet: ["収納", "シューズボックス"],
  storage_room: ["収納", "納戸"],
  underfloor_storage: ["収納", "床下収納"],
  air_conditioner: ["冷暖房", "エアコン"],
  floor_heating: ["冷暖房", "床暖房"],
  gas_heating: ["冷暖房", "ガス暖房"],
  ventilation: ["冷暖房", "24 時間換気"],
  double_glazing: ["冷暖房", "複層ガラス"],
  internet_ready: ["通信", "インターネット対応"],
  free_internet: ["通信", "インターネット無料"],
  wifi: ["通信", "Wi-Fi"],
  cable_tv: ["通信", "ケーブルテレビ"],
  bs_antenna: ["通信", "BS アンテナ"],
  cs_antenna: ["通信", "CS アンテナ"],
  elevator: ["共用施設", "エレベーター"],
  delivery_box: ["共用施設", "宅配ボックス"],
  bicycle_parking: ["共用施設", "駐輪場"],
  motorcycle_parking: ["共用施設", "バイク置き場"],
  garbage_anytime: ["共用施設", "24 時間ごみ出しできる"],
  lounge: ["共用施設", "ラウンジ"],
};

/** 設備を、分けごとにまとめたもの。 */
export const EQUIPMENT_GROUPS = GROUPS.map((name) => ({
  name,
  choices: Object.entries(EQUIPMENT)
    .filter(([, [group]]) => group === name)
    .map(([value, [, label]]) => ({ value: value as Equipment, label })),
}));
