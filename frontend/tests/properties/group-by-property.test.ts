import { expect, test } from "vitest";
import type { MemoSummary } from "../../src/api";
import { groupByProperty } from "../../src/properties/group-by-property";

function memo(id: number, property_id: number): MemoSummary {
  return {
    id,
    property_id,
    // 同じ名前の物件があっても、混ぜない
    property_name: "見本レジデンス",
    created_at: "2026-01-01T00:00:00Z",
  };
}

test("物件ごとに分け、新しい順のまま並べる", () => {
  const groups = groupByProperty([memo(4, 7), memo(3, 8), memo(2, 7)]);

  expect(
    groups.map(({ propertyId, items }) => [
      propertyId,
      items.map(({ id }) => id),
    ]),
  ).toEqual([
    [7, [4, 2]],
    [8, [3]],
  ]);
});
