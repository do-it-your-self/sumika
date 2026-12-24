import { expect, test } from "vitest";
import { labelBases } from "./basis-label";
import type { Basis } from "./conversation";

function measured(name: string): Basis {
  return {
    type: "fact",
    fact_id: 1,
    name,
    source: "measured_3dgs",
    objects: [],
  };
}

test("同じ種類の根拠は、1 つの札にまとめる", () => {
  const labels = labelBases([
    measured("窓の幅"),
    measured("窓の高さ"),
    measured("窓の幅"),
  ]);

  expect(labels).toEqual([
    { type: "fact", text: "測った値：窓の幅、窓の高さ" },
  ]);
});

test("根拠の種類ごとに、別の札にする", () => {
  const labels = labelBases([
    { type: "document", document_id: 1, title: "設備の一覧" },
    measured("窓の幅"),
    {
      type: "fact",
      fact_id: 2,
      name: "窓の幅",
      source: "human_input",
      objects: [],
    },
    {
      type: "fact",
      fact_id: 3,
      name: "窓の高さ",
      source: "ai_estimate",
      objects: [],
    },
    { type: "general_knowledge" },
  ]);

  expect(labels.map(({ text }) => text)).toEqual([
    "物件資料：設備の一覧",
    "測った値：窓の幅",
    "人が入力した値：窓の幅",
    "AI が推定した値：窓の高さ",
    "一般知識で補足",
  ]);
});
