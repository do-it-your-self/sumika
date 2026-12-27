/** 物件ごとの設定の画面。address は、/company/properties/番号/ の後に付ける。 */
export const SETTINGS = [
  { address: "information", name: "物件情報" },
  { address: "walk-area", name: "歩ける範囲" },
  { address: "rooms", name: "部屋" },
  { address: "floor-plans", name: "間取り図" },
  { address: "documents", name: "資料" },
  { address: "security", name: "防犯" },
];

/** 物件を開いて、自動で最初の設定に移ったしるし。このときは、画面を下へ送らない。 */
export const OPENED_BY_DEFAULT = { openedByDefault: true };
