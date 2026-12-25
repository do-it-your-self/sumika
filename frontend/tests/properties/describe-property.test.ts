import { expect, test } from "vitest";
import {
  describeHidden,
  describePrice,
} from "../../src/properties/describe-property";

test("賃貸は 1 か月の価格と分かるように書く", () => {
  expect(describePrice({ deal_type: "rent", price_yen: 98000 })).toBe(
    "賃貸 月 98,000 円",
  );
  expect(describePrice({ deal_type: "sale", price_yen: 34800000 })).toBe(
    "売却 34,800,000 円",
  );
});

test("価格が決まっていなければ、未定と書く", () => {
  expect(describePrice({ deal_type: "rent", price_yen: null })).toBe(
    "賃貸 価格未定",
  );
});

test("一般ユーザーに見えない物件だけ、理由を出す", () => {
  const now = new Date(2027, 0, 10, 10, 0);
  const past = new Date(2027, 0, 10, 9, 59).toISOString();
  const future = new Date(2027, 0, 11, 9, 0).toISOString();

  expect(describeHidden({ published: true, listed_at: past }, now)).toBe(
    undefined,
  );
  expect(describeHidden({ published: true, listed_at: future }, now)).toBe(
    "2027/01/11 9:00 から掲載",
  );
  expect(describeHidden({ published: false, listed_at: past }, now)).toBe(
    "非公開",
  );
});
