import type { SparkRenderer } from "@sparkjsdev/spark";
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

const fakeHouse = (splatCount: number) => ({
  packedSplats: {
    packedArray: new Uint32Array(splatCount * 4),
    numSplats: splatCount,
  },
});

function fakeSpark() {
  return {
    current: { mapping: [{ node: fakeHouse(ALL) }] },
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
      postMessage(request: PickRequest, transfer: Transferable[]) {
        requests.push(request.kind);
        // ブラウザーと同じく、渡した配列を空にする
        structuredClone(request, { transfer });
      }
    },
  );
  camera = new PerspectiveCamera(60, 16 / 9, 0.05, 100);
  spark = fakeSpark();
  const culling = new ViewCulling(spark as unknown as SparkRenderer, camera);
  culling.start();
});

/** from から描き、描いた粒の数を返す。 */
function draw(from = camera): number {
  spark.onBeforeRender(null, null, from);
  return spark.geometry.instanceCount;
}

function finishSorting(ordering = new Uint32Array(8)) {
  const result = { ordering, activeSplats: ALL };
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

test("家の粒が選び直されたら、並べ替えた順番より先に、新しい粒の場所を渡す", () => {
  draw();
  finishPicking([3, 1]);
  spark.current.mapping = [{ node: fakeHouse(20_000) }];
  requests = [];
  finishSorting();
  finishSorting();

  expect(requests).toEqual(["house", "order", "pick", "order"]);
  expect(draw()).toBe(ALL);
  // 1 つ目は、前の順番から選んだもの
  finishPicking([1]);
  draw();
  finishPicking(Array(18_000).fill(1));
  expect(draw()).toBe(18_000);
});

test("GPU へ送る前の順番は、もらわずに写す", () => {
  const ordering = new Uint32Array(8);
  spark.orderingTexture.image.data = ordering;
  finishSorting(ordering);
  expect(ordering).toHaveLength(8);

  spark.orderingTexture.image.data = new Uint32Array(8);
  finishSorting(ordering);
  expect(ordering).toHaveLength(0);
});

test("別の視点から描くときは、全部の粒を描く", () => {
  draw();
  finishPicking([3, 1]);

  expect(draw(camera.clone())).toBe(ALL);
});
