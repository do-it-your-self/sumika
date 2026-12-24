interface OfProperty {
  property_id: number;
  property_name: string;
}

export interface PropertyGroup<Item> {
  propertyId: number;
  propertyName: string;
  items: Item[];
}

/** 会話やメモを、物件ごとに分ける。新しい順に渡すと、物件も、一番新しいものの順に並ぶ。 */
export function groupByProperty<Item extends OfProperty>(
  items: Item[],
): PropertyGroup<Item>[] {
  const groups = new Map<number, PropertyGroup<Item>>();
  for (const item of items) {
    const group = groups.get(item.property_id) ?? {
      propertyId: item.property_id,
      propertyName: item.property_name,
      items: [],
    };
    group.items.push(item);
    groups.set(group.propertyId, group);
  }
  return [...groups.values()];
}
