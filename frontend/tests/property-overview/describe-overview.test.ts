import { expect, test } from "vitest";
import {
  describeBuildingAge,
  describeFee,
  listHighlights,
  listTabs,
} from "../../src/property-overview/describe-overview";

const NOW = new Date(2026, 11, 27);

test.each([
  ["2018-10", "8 年"],
  ["2018-12", "8 年"],
  ["2017-12", "9 年"],
  ["2019-01", "7 年"],
  ["2026-01", "1 年未満"],
  ["2026-12", "1 年未満"],
  ["2027-01", undefined],
  [null, undefined],
])("築年数は、今日の日付で数える（%s）", (builtMonth, age) => {
  expect(describeBuildingAge(builtMonth, NOW)).toBe(age);
});

test("費用は、月数か円で書き、0 は「なし」と書く", () => {
  expect(describeFee({ unit: "months", amount: 1.5 })).toBe("1.5 か月");
  expect(describeFee({ unit: "yen", amount: 85000 })).toBe("85,000 円");
  expect(describeFee({ unit: "yen", amount: 0 })).toBe("なし");
});

test("大きく出す情報は、いちばん近い駅を選び、空のものを除く", () => {
  const stations = [
    { name: "遠い駅", walk_minutes: 12 },
    { name: "時間なし" },
    { name: "近い", walk_minutes: 4 },
  ];

  expect(listHighlights({ stations, direction: "south" }, NOW)).toEqual([
    { label: "近い駅から", value: "徒歩 4 分" },
    { label: "向き", value: "南" },
  ]);
  expect(listHighlights({ stations: [{ name: "時間なし" }] }, NOW)).toEqual([]);
});

test("空の項目と、中身の無い分けは出さない", () => {
  const overview = {
    stations: [{ name: "見本", line: "見本線" }],
    management_fee_yen: 0,
    transaction_role: "owner" as const,
    contract_period: "2 年",
    floor: 3,
  };

  expect(listTabs({ overview, deal_type: "sale" })).toEqual([
    {
      key: "costs",
      name: "費用と契約",
      columns: [
        [{ label: "管理費・共益費", values: ["なし"] }],
        [
          { label: "契約の期間", values: ["2 年"] },
          { label: "取引態様", values: ["売主"] },
        ],
      ],
    },
    {
      key: "building",
      name: "交通と建物",
      columns: [[{ label: "交通", values: ["見本線 見本駅"] }]],
    },
  ]);
  expect(listTabs({ overview: {}, deal_type: "rent" })).toEqual([]);
});

test("設備は、選んだ順ではなく、決めた順に、分けごとに並べる", () => {
  const overview = {
    equipment: ["elevator", "washlet", "separate_bath"] as const,
  };

  const [tab] = listTabs({
    overview: { equipment: [...overview.equipment] },
    deal_type: "rent",
  });

  expect(tab.columns).toEqual([
    [
      { label: "バス・トイレ", values: ["バス・トイレ別、温水洗浄便座"] },
      { label: "共用施設", values: ["エレベーター"] },
    ],
  ]);
});
