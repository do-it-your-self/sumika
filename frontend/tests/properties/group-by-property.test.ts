import { expect, test } from "vitest";
import type { ConversationSummary } from "../../src/api";
import { groupByProperty } from "../../src/properties/group-by-property";

function conversation(id: number, property_id: number): ConversationSummary {
  return {
    id,
    property_id,
    // 同じ名前の物件があっても、混ぜない
    property_name: "見本レジデンス",
    started_at: "2026-01-01T00:00:00Z",
    first_question: "窓の幅は？",
  };
}

test("物件ごとに分け、新しい順のまま並べる", () => {
  const groups = groupByProperty([
    conversation(4, 7),
    conversation(3, 8),
    conversation(2, 7),
  ]);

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
