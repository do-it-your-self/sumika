import { expect, test } from "vitest";
import {
  linkToViewpoint,
  viewpointInLink,
} from "../../src/viewing/viewpoint-in-link";

test("リンクにした視点を、同じ視点に戻せる", () => {
  const viewpoint = { x: 1.25, y: 1.5, z: -3e-7, yaw: 0.5, pitch: -0.25 };
  const link = new URL(linkToViewpoint(7, viewpoint), "http://localhost");

  expect(link.pathname).toBe("/properties/7/viewing");
  expect(viewpointInLink(link.searchParams)).toEqual(viewpoint);
});

test.each([
  "",
  "?viewpoint=1,2,3",
  "?viewpoint=1,2,3,4,a",
  "?viewpoint=1,2,3,4,Infinity",
])("視点として読めないリンクなら、視点は無い：%s", (query) => {
  expect(viewpointInLink(new URLSearchParams(query))).toBeNull();
});
