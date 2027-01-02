import type { DocumentPage } from "../api";
import type { Basis } from "./conversation";

export interface BasisLabel {
  type: Basis["type"];
  text: string;
  /** 押すと開ける、元のページ */
  page?: DocumentPage;
}

const FACT_SOURCES = {
  measured_3dgs: "測った値",
  human_input: "人が入力した値",
  ai_estimate: "AI が推定した値",
};

/** 資料、スキャンの値、部屋の地図のどれか。一般の知識と画面の絵は、この家のデータではない。 */
export function isFromHouseData({ type }: Basis) {
  return type !== "general_knowledge" && type !== "screen";
}

/**
 * 段落の根拠を、札の言葉にする。同じ種類の根拠は、1 つの札にまとめる。
 * 元のページを開けるものは、ページごとに別の札にする。
 */
export function labelBases(bases: Basis[]): BasisLabel[] {
  const pages = bases.flatMap((basis) => {
    if (basis.type !== "document" || !basis.page) return [];
    return [labelPage(basis.title, basis.page)];
  });
  return [...labelKinds(bases.filter((basis) => !hasPage(basis))), ...pages];
}

function hasPage(basis: Basis) {
  return basis.type === "document" && Boolean(basis.page);
}

function labelPage(title: string, page: DocumentPage): BasisLabel {
  const text = `物件資料：${title}`;
  if (page.page_number === null) return { type: "document", text, page };
  return {
    type: "document",
    text: `${text} ${page.page_number} ページ目`,
    page,
  };
}

function labelKinds(bases: Basis[]): BasisLabel[] {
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
    case "relation":
      return { title: "3D での位置", name: basis.name };
    case "room":
      return { title: "部屋の地図" };
    case "screen":
      return { title: "画面を見て答えた" };
    case "general_knowledge":
      return { title: "一般知識で補足" };
  }
}
