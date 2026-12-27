import type { SparkRenderer, SplatMesh } from "@sparkjsdev/spark";
import {
  DataTexture,
  type InstancedBufferGeometry,
  MathUtils,
  type PerspectiveCamera,
  type Quaternion,
  RGBAIntegerFormat,
  UnsignedIntType,
} from "three";
import type { PickRequest } from "./pick-worker";
import { covers, type ViewRange, widenView } from "./view-range";

/** 粒の番号を入れるテクスチャの幅。ライブラリのシェーダーが読む形に合わせる */
const TEXTURE_WIDTH = 4096;
const SPLATS_PER_ROW = TEXTURE_WIDTH * 4;
/** 選んだときからこれだけ向きが変わったら、選び直す（ラジアン）。余裕を使い切る前に間に合わせる */
const TURNED = MathUtils.degToRad(5);

interface Selection {
  range: ViewRange;
  facing: Quaternion;
  /** 何回目の並べ替えから選んだか */
  sortCount: number;
}

/**
 * 視界とその周りにある粒だけを選び、GPU に渡す粒を減らす。選んだ範囲が今の視界を
 * 含まない間は、全部の粒を渡す。GPU は視界の外の粒を捨てるので、どちらでも同じ絵になる。
 */
export class ViewCulling {
  private readonly worker = new Worker(
    new URL("./pick-worker.ts", import.meta.url),
    { type: "module" },
  );
  private texture?: DataTexture;
  /** 粒の場所を worker に渡してある家 */
  private house?: SplatMesh;
  private sortCount = 0;
  private picking?: Selection;
  private picked?: Selection & { splatCount: number };

  constructor(
    private readonly spark: SparkRenderer,
    private readonly camera: PerspectiveCamera,
  ) {}

  /** 粒を選び始める。粒の並べ替えを 1 度終えてから呼ぶ。 */
  start(): void {
    const { spark, worker } = this;
    const { sortWorker, orderingTexture } = spark;
    if (!sortWorker || !orderingTexture) return;

    worker.onmessage = ({ data }) => this.receive(data);
    this.sendSortedHouse();
    const firstOrder = orderingTexture.image.data as Uint32Array;
    this.send({
      kind: "order",
      order: firstOrder.slice(0, spark.activeSplats),
    });

    // ライブラリが先に受け取り、新しい順番を GPU へ送り終えているので、写さずにもらう
    sortWorker.worker.addEventListener("message", ({ data }) => {
      const { ordering, activeSplats } = data.result;
      let order = ordering.subarray(0, activeSplats);
      // 粒が増えると、ライブラリはテクスチャを作り直し、次に描くときに送る
      if (spark.orderingTexture?.image.data === ordering) order = order.slice();
      this.sortCount += 1;
      this.sendSortedHouse();
      this.send({ kind: "order", order }, [order.buffer]);
      this.pick();
    });

    const prepare = spark.onBeforeRender;
    spark.onBeforeRender = (renderer, scene, camera) => {
      prepare.call(spark, renderer, scene, camera);
      // 点が見えるかを調べるときなどは、別の視点から描く
      if (camera === this.camera) this.narrow(this.texture);
    };
  }

  dispose(): void {
    this.worker.terminate();
    this.texture?.dispose();
  }

  /** 並べ替えた粒が、前と別の家のものなら、その粒の場所を worker に渡す。 */
  private sendSortedHouse(): void {
    // 並べ替えている間は、ライブラリは家を入れ替えない
    const house = this.spark.current.mapping[0].node as SplatMesh;
    const { packedArray, numSplats } = house.packedSplats ?? {};
    if (house === this.house || !packedArray || !numSplats) return;
    this.house = house;
    this.send({ kind: "house", packedArray, splatCount: numSplats });

    const rows = Math.ceil(numSplats / SPLATS_PER_ROW);
    // 前の家から選んだ粒が、あとから届くことがあるので、小さくはしない
    if (this.texture && this.texture.image.height >= rows) return;
    this.texture?.dispose();
    this.texture = new DataTexture(
      new Uint32Array(rows * SPLATS_PER_ROW),
      TEXTURE_WIDTH,
      rows,
      RGBAIntegerFormat,
      UnsignedIntType,
    );
    this.texture.internalFormat = "RGBA32UI";
  }

  /** 今の視界に足りる粒を選んであれば、これから描く粒を、それだけにする。 */
  private narrow(texture: DataTexture | undefined): void {
    const { spark, camera, picked } = this;
    const isCurrent = picked?.sortCount === this.sortCount;
    if (!isCurrent || picked.facing.angleTo(camera.quaternion) > TURNED) {
      this.pick();
    }
    if (!isCurrent || !covers(picked.range, camera, spark.clipXY)) return;

    spark.uniforms.ordering.value = texture as DataTexture;
    const geometry = spark.geometry as InstancedBufferGeometry;
    geometry.instanceCount = picked.splatCount;
  }

  private pick(): void {
    if (this.picking) return;
    const { spark, camera, sortCount } = this;
    const range = widenView(camera, spark.clipXY);
    this.picking = { range, facing: camera.quaternion.clone(), sortCount };
    this.send({ kind: "pick", range });
  }

  private receive(splats: Uint32Array): void {
    const { texture, picking } = this;
    if (!texture || !picking) return;
    (texture.image.data as Uint32Array).set(splats);
    // 使う行だけを GPU に送る
    for (let start = 0; start < splats.length; start += SPLATS_PER_ROW) {
      texture.addUpdateRange(start, SPLATS_PER_ROW);
    }
    texture.needsUpdate = true;
    this.picked = { ...picking, splatCount: splats.length };
    this.picking = undefined;
  }

  private send(request: PickRequest, transfer: Transferable[] = []): void {
    this.worker.postMessage(request, transfer);
  }
}
