import { expect, test } from "vitest";
import type { RoomShape } from "../../src/api";
import {
  findCurrentFloor,
  findCurrentRoom,
} from "../../src/rooms/current-room";

function room(name: string, floor_height_m: number, left: number): RoomShape {
  const right = left + 2;
  return {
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

const FLOORS = [-2, 1];

function standAt(x: number, y: number, z = 1) {
  return { x, y, z, yaw: 0, pitch: 0 };
}

function roomAt(x: number, y: number) {
  const viewpoint = standAt(x, y);
  return findCurrentRoom(HOUSE, findCurrentFloor(FLOORS, viewpoint), viewpoint);
}

test("上下に重なる部屋は、目の高さで見分ける", () => {
  expect(roomAt(1, -0.5)?.name).toBe("リビング");
  expect(roomAt(3, -0.5)?.name).toBe("台所");
  expect(roomAt(1, 2.5)?.name).toBe("寝室");
});

test("部屋の外では、どの部屋でもない", () => {
  expect(roomAt(5, -0.5)).toBeUndefined();
  // 1 階の台所の真上だが、2 階には部屋が無い
  expect(roomAt(3, 2.5)).toBeUndefined();
});

test("階段を上りきって目が 2 階の床を越えたら、2 階にいる", () => {
  expect(findCurrentFloor(FLOORS, standAt(0, 0.1))).toBe(-2);
  expect(findCurrentFloor(FLOORS, standAt(0, 1.1))).toBe(1);
  expect(findCurrentFloor(FLOORS, standAt(0, -3))).toBeUndefined();
  expect(findCurrentFloor(FLOORS, standAt(0, 4))).toBeUndefined();
});
