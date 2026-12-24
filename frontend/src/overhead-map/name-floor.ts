/** 階の名前。家の中の床を、低い順に 1 階、2 階と数える。 */
export function nameFloor(floorHeights: number[], floorHeight: number): string {
  return `${floorHeights.indexOf(floorHeight) + 1} 階`;
}
