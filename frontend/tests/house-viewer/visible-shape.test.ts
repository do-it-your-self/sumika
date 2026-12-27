import { SparkRenderer } from "@sparkjsdev/spark";
import type { WebGLRenderer } from "three";
import { expect, test } from "vitest";
import { paintMarked } from "../../src/house-viewer/visible-shape";

test("ライブラリのシェーダーを、印の付いた粒だけを白く塗るように変える", () => {
  const renderer = { getContext: () => ({ getExtension: () => null }) };
  const { vertexShader } = new SparkRenderer({
    renderer: renderer as unknown as WebGLRenderer,
  }).material;

  const painted = paintMarked(vertexShader);

  expect(vertexShader).toContain("vRgba = rgba;");
  expect(painted).not.toContain("vRgba = rgba;");
  expect(painted).toContain("texelFetch(marks");
});
