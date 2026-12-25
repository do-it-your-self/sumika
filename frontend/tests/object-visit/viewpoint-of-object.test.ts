import { expect, test } from "vitest";
import type { ObjectDetail } from "../../src/api";
import { viewpointOfObject } from "../../src/object-visit/viewpoint-of-object";

const OBJECT: ObjectDetail = {
  id: 1,
  entity_id: 1,
  local_id: 1,
  label: { label_id: 1, name: "window", ja: "窓", kind: "object" },
  splat_count: 10,
  box_min: [3, 1, -1],
  box_max: [5, 3, 1],
  thumbnail_photo_id: 2,
  opening: null,
  facts: {},
  thumbnail: {
    photo_id: 2,
    box_px: null,
    viewer_camera: {
      position: [2, 2, 0],
      quaternion: [0, 0, 0, 1],
      fov_y_deg: 60,
      aspect: 2,
    },
  },
};

test("写真を撮った所から、物の真ん中を見る", () => {
  const viewpoint = viewpointOfObject(OBJECT);

  expect(viewpoint).toMatchObject({ x: 2, y: 2, z: 0, pitch: 0 });
  // 右（+x）を向く
  expect(viewpoint?.yaw).toBeCloseTo(-Math.PI / 2);
});

test("写真が無い物には、見る所が無い", () => {
  expect(viewpointOfObject({ ...OBJECT, thumbnail: null })).toBeNull();
});
