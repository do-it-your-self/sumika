import type { Basis } from "./conversation";

export interface BasisLabel {
  type: Basis["type"];
  text: string;
}

const FACT_SOURCES = {
  measured_3dgs: "測った値",
  human_input: "人が入力した値",
  ai_estimate: "AI が推定した値",
};

/** 段落の根拠を、札の言葉にする。同じ種類の根拠は、1 つの札にまとめる。 */
export function labelBases(bases: Basis[]): BasisLabel[] {
  const labels = new Map<string, { type: Basis["type"]; names: Set<string> }>();
  for (const basis of bases) {
    const { title, name } = describe(basis);
    const label = labels.get(title) ?? { type: basis.type, names: new Set() };
    if (name) label.names.add(name);
    labels.set(title, label);
  }
  return [...labels].map(([title, { type, names }]) => {
    if (names.size === 0) return { type, text: title };
    return { type, text: `${title}：${[...names].join("、")}` };
  });
}

function describe(basis: Basis): { title: string; name?: string } {
  switch (basis.type) {
    case "document":
      return { title: "物件資料", name: basis.title };
    case "fact":
      return { title: FACT_SOURCES[basis.source], name: basis.name };
    case "general_knowledge":
      return { title: "一般知識で補足" };
  }
}
