import { expect, test } from "vitest";
import {
  describeFailure,
  POSITIVE_NUMBER,
  readNewProperty,
  toDateTimeInput,
  WHOLE_NUMBER,
} from "../../src/property-registration/property-form";

function fill(changes: Record<string, string> = {}) {
  const form = new FormData();
  const values = {
    name: "見本レジデンス 101",
    address: "見本県見本市 1-2-3",
    dealType: "sale",
    price: "34,800,000",
    layout: "2LDK",
    floorArea: "64.8",
    published: "yes",
    listedAt: "2027-01-10T10:00",
    "label-7": "家の中",
    "label-9": "家の外",
    default: "9",
    ...changes,
  };
  for (const [name, value] of Object.entries(values)) form.set(name, value);
  form.append("splat", "7");
  form.append("splat", "9");
  return form;
}

test("フォームの入力を、API に送る形にする", () => {
  expect(readNewProperty(fill())).toEqual({
    name: "見本レジデンス 101",
    address: "見本県見本市 1-2-3",
    deal_type: "sale",
    price_yen: 34800000,
    layout: "2LDK",
    floor_area_m2: 64.8,
    published: true,
    listed_at: new Date(2027, 0, 10, 10, 0).toISOString(),
    scans: [
      { splat_file_id: 7, label: "家の中", is_default: false },
      { splat_file_id: 9, label: "家の外", is_default: true },
    ],
  });
});

test("全角の数字を受け付け、空の価格は未定にする", () => {
  const property = readNewProperty(fill({ price: "", floorArea: "６４．８" }));

  expect(property).toMatchObject({ price_yen: null, floor_area_m2: 64.8 });
  expect(readNewProperty(fill({ price: "９８，０００" })).price_yen).toBe(
    98000,
  );
});

test.each([
  [
    WHOLE_NUMBER,
    ["98000", "98,000", "９８０００", "0"],
    ["-1", "9.8", "十万", ","],
  ],
  [
    POSITIVE_NUMBER,
    ["64.8", "６４．８", "0.5", "100"],
    ["0", "0.0", "64.", "-1"],
  ],
])("数字の入力欄は、数字だけを通す（%s）", (pattern, accepted, refused) => {
  const whole = new RegExp(`^(?:${pattern})$`, "v");
  expect(accepted.filter((text) => !whole.test(text))).toEqual([]);
  expect(refused.filter((text) => whole.test(text))).toEqual([]);
});

test("日時の入力欄には、このパソコンの時刻を入れる", () => {
  const date = new Date(2027, 0, 10, 9, 5);

  expect(toDateTimeInput(date)).toBe("2027-01-10T09:05");
});

test("API が文で返した理由は、そのまま出す", () => {
  expect(describeFailure({ detail: "会社がまだ登録されていません" })).toBe(
    "会社がまだ登録されていません",
  );
  expect(describeFailure({ detail: [{ msg: "Field required" }] })).toMatch(
    /^登録できませんでした/,
  );
  expect(describeFailure(new TypeError("Failed to fetch"))).toMatch(
    /^登録できませんでした/,
  );
});
