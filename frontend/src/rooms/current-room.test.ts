import { expect, test } from "vitest";
import type { RoomDetail } from "../api";
import { findCurrentFloor, findCurrentRoom, floorsOf } from "./current-room";

function room(name: string, floor_height_m: number, left: number): RoomDetail {
  const right = left + 2;
  return {
    id: 0,
    name,
    floor_height_m,
    outline: [
      [left, 0],
      [right, 0],
      [right, 2],
      [left, 2],
    ],
  };
}

const HOUSE = [
  room("寝室", 1, 0),
  room("リビング", -2, 0),
  room("台所", -2, 2),
];

function standAt(x: number, y: number, z = 1) {
  return { x, y, z, yaw: 0, pitch: 0 };
}

test("上下に重なる部屋は、目の高さで見分ける", () => {
  expect(findCurrentRoom(HOUSE, standAt(1, -0.5))?.name).toBe("リビング");
  expect(findCurrentRoom(HOUSE, standAt(3, -0.5))?.name).toBe("台所");
  expect(findCurrentRoom(HOUSE, standAt(1, 2.5))?.name).toBe("寝室");
});

test("部屋の外では、どの部屋でもない", () => {
  expect(findCurrentRoom(HOUSE, standAt(5, -0.5))).toBeUndefined();
  // 1 階の台所の真上だが、2 階には部屋が無い
  expect(findCurrentRoom(HOUSE, standAt(3, 2.5))).toBeUndefined();
});

test("階段を上りきって目が 2 階の床を越えたら、2 階にいる", () => {
  const floors = floorsOf(HOUSE);

  expect(floors).toEqual([-2, 1]);
  expect(findCurrentFloor(floors, standAt(0, 0.1))).toBe(-2);
  expect(findCurrentFloor(floors, standAt(0, 1.1))).toBe(1);
  expect(findCurrentFloor(floors, standAt(0, -3))).toBeUndefined();
  expect(findCurrentFloor(floors, standAt(0, 4))).toBeUndefined();
});
