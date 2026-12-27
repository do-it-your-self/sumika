import { SparkRenderer } from "@sparkjsdev/spark";
import {
  Color,
  type InstancedBufferGeometry,
  type Object3D,
  PerspectiveCamera,
  Scene,
  type ShaderMaterial,
  type WebGLRenderer,
} from "three";
import { expect, test } from "vitest";
import {
  countFromNearest,
  OcclusionCulling,
} from "../../src/house-viewer/occlusion-culling";

const SPLAT_COUNT = 100;

/** 描く命令のたびに、読み始める場所と、描く粒の数を drawn に残す。 */
function createRecordingRenderer() {
  const drawn: { nearestSlot: number; count: number }[] = [];
  const record = (geometry: unknown, material: unknown) => {
    const { instanceCount } = geometry as InstancedBufferGeometry;
    const { nearestSlot } = (material as ShaderMaterial).uniforms;
    drawn.push({ nearestSlot: nearestSlot.value, count: instanceCount });
  };
  const renderer = {
    getContext: () => ({ getExtension: () => null }),
    getDrawingBufferSize: () => ({ x: 4, y: 4 }),
    setRenderTarget() {},
    render(scene: Object3D, camera: PerspectiveCamera) {
      const spark = scene.children[0];
      if (!(spark instanceof SparkRenderer)) return;
      const { geometry, material } = spark;
      (geometry as InstancedBufferGeometry).instanceCount = SPLAT_COUNT;
      (material.onBeforeRender as () => void)();
      record(geometry, material);
      (spark.onAfterRender as (...rest: unknown[]) => void)(
        null,
        scene,
        camera,
        geometry,
        material,
      );
    },
    renderBufferDirect(
      _camera: unknown,
      _scene: unknown,
      geometry: unknown,
      material: unknown,
    ) {
      record(geometry, material);
    },
  };
  return { renderer: renderer as unknown as WebGLRenderer, drawn };
}

test("どの粒も 1 度ずつ、手前から分けて描く", () => {
  const { renderer, drawn } = createRecordingRenderer();
  const spark = new SparkRenderer({ renderer });
  const { material } = spark;
  const culling = new OcclusionCulling(renderer, spark, new Color());

  culling.draw(new Scene().add(spark), new PerspectiveCamera());

  let nearestSlot = SPLAT_COUNT - 1;
  for (const step of drawn) {
    expect(step.nearestSlot).toBe(nearestSlot);
    nearestSlot -= step.count;
  }
  expect(drawn.length).toBeGreaterThan(1);
  expect(nearestSlot).toBe(-1);
  // 点が見えるかを調べるときは、もとの描き方を使う
  expect(spark.material).toBe(material);
});

test("ライブラリのシェーダーを、並びの後ろ（手前の粒）から読むように変える", () => {
  const { renderer } = createRecordingRenderer();
  const { vertexShader } = new SparkRenderer({ renderer }).material;

  expect(vertexShader).toContain("gl_InstanceID");
  expect(countFromNearest(vertexShader)).not.toMatch(
    /(?<!nearestSlot - )gl_InstanceID/,
  );
});
