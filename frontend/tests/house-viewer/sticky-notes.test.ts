import { PackedSplats } from "@sparkjsdev/spark";
import { type Mesh, type ShaderMaterial, Vector3 } from "three";
import { expect, test } from "vitest";
import {
  createPaper,
  faceOf,
  type StickyNote,
  StickyNotes,
} from "../../src/house-viewer/sticky-notes";
import {
  STICKY_HEIGHT,
  STICKY_WIDTH,
} from "../../src/house-viewer/sticky-size";

/** 正面（z の大きい方）から見て貼る付箋 */
function noteOf(id: number): StickyNote {
  return {
    id,
    point: [0, 0, 0],
    seenFrom: { x: 0, y: 0, z: 3 },
    color: "#ffe566",
  };
}

const turned = (axis: Vector3, normal: Vector3, away: Vector3) =>
  axis.clone().applyQuaternion(faceOf(normal, away));

test("壁の付箋は、上の端が上を向き、床の付箋は、見る人から遠い方を向く", () => {
  const top = new Vector3(0, 1, 0);
  const front = new Vector3(0, 0, 1);
  const away = new Vector3(0, -1, -2);

  const wall = new Vector3(1, 0, 0);
  expect(turned(front, wall, away).distanceTo(wall)).toBeLessThan(0.001);
  expect(turned(top, wall, away).distanceTo(top)).toBeLessThan(0.001);

  const floor = new Vector3(0, 1, 0);
  expect(turned(front, floor, away).distanceTo(floor)).toBeLessThan(0.001);
  expect(
    turned(top, floor, away).distanceTo(new Vector3(0, 0, -1)),
  ).toBeLessThan(0.001);
});

test("紙は A4 の大きさで、上の端は貼り付き、下の端は手前に浮く", () => {
  const { position } = createPaper().attributes;
  const corners = Array.from({ length: position.count }, (_, i) =>
    new Vector3().fromBufferAttribute(position, i),
  );
  const depthAt = (y: number) =>
    Math.max(...corners.filter((c) => c.y === y).map(({ z }) => z));
  const top = Math.max(...corners.map(({ y }) => y));

  expect(top * 2).toBeCloseTo(0.297);
  expect(Math.max(...corners.map(({ x }) => x)) * 2).toBeCloseTo(0.21);
  expect(depthAt(top)).toBe(0);
  expect(depthAt(-top)).toBeGreaterThan(0.03);
});

test("同じ所に貼った付箋は、重ならないように、右へ 3 枚、次の段へと並べる", () => {
  const notes = new StickyNotes();

  const centers = notes
    .place([1, 2, 3, 4].map(noteOf), new PackedSplats())
    .map(({ center }) => center);

  const [[x1, y1], [x2, y2], [x3], [x4, y4]] = centers;
  expect(x2 - x1).toBeGreaterThan(STICKY_WIDTH);
  expect(x3 - x2).toBeGreaterThan(STICKY_WIDTH);
  expect(y2).toBeCloseTo(y1);
  expect(x4).toBeCloseTo(x1);
  expect(y1 - y4).toBeGreaterThan(STICKY_HEIGHT);
});

test("指した 1 枚だけを強調し、貼り替えると、前の付箋は残さない", () => {
  const notes = new StickyNotes();
  notes.place([1, 2].map(noteOf), new PackedSplats());
  const outlined = () =>
    notes.group.children
      .map((mesh) => (mesh as Mesh).material as ShaderMaterial)
      .filter(({ uniforms }) => "isOutlined" in uniforms)
      .map(({ uniforms }) => uniforms.isOutlined.value);

  notes.outline(2);
  expect(outlined()).toEqual([false, true]);
  notes.outline(null);
  expect(outlined()).toEqual([false, false]);

  notes.place([], new PackedSplats());
  expect(notes.group.children).toEqual([]);
});
