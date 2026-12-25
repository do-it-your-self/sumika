import type { PackedSplats, SparkRenderer } from "@sparkjsdev/spark";
import { PerspectiveCamera } from "three";
import { beforeEach, expect, test, vi } from "vitest";
import type { PickRequest } from "../../src/house-viewer/pick-worker";
import { ViewCulling } from "../../src/house-viewer/view-culling";

const ALL = 5;
const EVERY_ORDER = "全部の粒の順番";

let requests: PickRequest["kind"][];
let finishPicking: (splats: number[]) => void;
let camera: PerspectiveCamera;
let spark: ReturnType<typeof fakeSpark>;

function fakeSpark() {
  return {
    sortWorker: { worker: new EventTarget() },
    orderingTexture: { image: { data: new Uint32Array(8) } },
    activeSplats: ALL,
    clipXY: 1.4,
    uniforms: { ordering: { value: EVERY_ORDER as unknown } },
    geometry: { instanceCount: 0 },
    /** ライブラリは、描く前に毎回、全部の粒を描く設定にする */
    onBeforeRender(..._args: unknown[]) {
      this.uniforms.ordering.value = EVERY_ORDER;
      this.geometry.instanceCount = ALL;
    },
  };
}

beforeEach(() => {
  requests = [];
  vi.stubGlobal(
    "Worker",
    class {
      onmessage?: (event: { data: Uint32Array }) => void;
      constructor() {
        finishPicking = (splats) =>
          this.onmessage?.({ data: Uint32Array.from(splats) });
      }
      postMessage({ kind }: PickRequest) {
        requests.push(kind);
      }
    },
  );
  camera = new PerspectiveCamera(60, 16 / 9, 0.05, 100);
  spark = fakeSpark();
  const culling = new ViewCulling(spark as unknown as SparkRenderer, camera);
  culling.start({
    packedArray: new Uint32Array(ALL * 4),
    numSplats: ALL,
  } as PackedSplats);
});

/** from から描き、描いた粒の数を返す。 */
function draw(from = camera): number {
  spark.onBeforeRender(null, null, from);
  return spark.geometry.instanceCount;
}

function finishSorting() {
  const result = { ordering: new Uint32Array(8), activeSplats: ALL };
  const { worker } = spark.sortWorker;
  worker.dispatchEvent(new MessageEvent("message", { data: { result } }));
}

test("選び終えるまでは全部の粒を描き、終えたら選んだ粒だけを描く", () => {
  expect(draw()).toBe(ALL);
  finishPicking([3, 1]);

  expect(draw()).toBe(2);
  expect(spark.uniforms.ordering.value).not.toBe(EVERY_ORDER);
});

test("急に見回して、選んだ範囲から外れたら、全部の粒を描いて選び直す", () => {
  draw();
  finishPicking([3, 1]);
  camera.rotation.y = 1;
  requests = [];

  expect(draw()).toBe(ALL);
  expect(requests).toEqual(["pick"]);
  finishPicking([4, 2, 0]);
  expect(draw()).toBe(3);
});

test("並べ替えが終わったら、前の順番から選んだ粒は使わず、選び直す", () => {
  draw();
  finishPicking([3, 1]);
  requests = [];
  finishSorting();

  expect(requests).toEqual(["order", "pick"]);
  expect(draw()).toBe(ALL);
  finishPicking([1, 3]);
  expect(draw()).toBe(2);
});

test("選んでいる途中で並べ替えが終わったら、その結果は使わない", () => {
  draw();
  finishSorting();
  finishPicking([3, 1]);

  expect(draw()).toBe(ALL);
});

test("別の視点から描くときは、全部の粒を描く", () => {
  draw();
  finishPicking([3, 1]);

  expect(draw(camera.clone())).toBe(ALL);
});
