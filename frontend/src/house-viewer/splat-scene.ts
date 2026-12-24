import {
  PackedSplats,
  SparkRenderer,
  SplatFileType,
  SplatMesh,
} from "@sparkjsdev/spark";
import {
  Color,
  MathUtils,
  PerspectiveCamera,
  Scene,
  WebGLRenderer,
} from "three";
import { tintSplats } from "./tint-splats";
import type { Viewpoint } from "./viewpoint";

/** 縦の画角（度） */
const FIELD_OF_VIEW = 60;
/** 1 粒を塗る広さ。既定の √8 から狭めても見た目はほぼ同じで、塗る量が減る */
const MAX_STD_DEV = Math.sqrt(5);
/** 描く画素数の上限。描く時間は画素数にほぼ比例するので、細かい画面でも滑らかに保つ */
const MAX_PIXELS = 1920 * 1080;
/** 1 フレームで進める秒数の上限。隠れていた画面に戻ったとき、遠くまで進まないようにする */
const MAX_FRAME_SECONDS = 0.1;
/** 粒を並べた位置からこれより離れたら、並べ直すまで描かない（メートル）。歩く間は届かない長さ */
const MAX_SORT_LAG = 1;
/** 光らせる色。木や壁に多い暖かい色に紛れない水色 */
const HIGHLIGHT_COLOR = new Color(0.1, 0.85, 1);

/** 家の Splat を、渡された視点から描く。 */
export class SplatScene {
  readonly canvas: HTMLCanvasElement;
  private readonly renderer: WebGLRenderer;
  private readonly spark: SparkRenderer;
  private readonly scene = new Scene();
  // 5 cm 先から 100 m 先までを描く
  private readonly camera = new PerspectiveCamera(FIELD_OF_VIEW, 1, 0.05, 100);
  private house?: SplatMesh;
  /** 離れた所へ移り、粒を並べ直している間 */
  private isArriving = false;
  // GPU のリセットなどで絵が消えたあと、粒の並べ替えからやり直して戻す
  private readonly restore = () => {
    // 並べ替えの途中で消えると、この印が残り、次の並べ替えが始まらなくなる
    this.spark.sorting = false;
    void this.spark.update({ scene: this.scene, camera: this.camera });
  };

  constructor(container: HTMLElement) {
    // 粒の縁はもともとなだらかなので、アンチエイリアスは使わない
    this.renderer = new WebGLRenderer({
      antialias: false,
      powerPreference: "high-performance",
    });
    this.canvas = this.renderer.domElement;
    this.canvas.className = "size-full";
    container.append(this.canvas);

    this.spark = new SparkRenderer({
      renderer: this.renderer,
      maxStdDev: MAX_STD_DEV,
    });
    this.scene.add(this.spark);
    const { backgroundColor } = getComputedStyle(container);
    this.scene.background = new Color(backgroundColor);
    // 左右の向きを決めてから、上下に傾ける
    this.camera.rotation.order = "YXZ";
    this.canvas.addEventListener("webglcontextrestored", this.restore);
  }

  /** 家のファイル（SOG 形式）を展開し、start から見た姿を描く。 */
  async load(fileBytes: ArrayBuffer, start: Viewpoint): Promise<void> {
    // LoD は使わない。粒の番号が付け直され、どの粒がどの物かが分からなくなる
    const packedSplats = new PackedSplats({
      fileBytes,
      fileType: SplatFileType.PCSOGSZIP,
    });
    // SplatMesh に fileBytes を渡すと、表示している間も、使い終えた中身を持ち続ける
    const house = new SplatMesh({ packedSplats });
    this.house = house;
    this.scene.add(house);
    await house.initialized;

    // 粒を奥から順に並べ終えてから描き、崩れた姿を見せない
    this.placeCamera(start);
    await this.spark.update({ scene: this.scene, camera: this.camera });
    this.fitToDisplay();
    this.renderer.render(this.scene, this.camera);
  }

  /** 番号で選んだ粒を光らせる。返した関数で、元の色に戻す。 */
  highlight(splats: number[]): () => void {
    const { house } = this;
    if (!house?.packedSplats) return () => {};
    const restoreColors = tintSplats(
      house.packedSplats,
      splats,
      HIGHLIGHT_COLOR,
    );
    const redraw = () => {
      house.updateVersion();
      this.spark.setDirty();
    };
    redraw();
    return () => {
      restoreColors();
      redraw();
    };
  }

  /**
   * advance を毎フレーム呼び、返ってきた視点から描く。advance には、前のフレーム
   * からの秒数を渡す。返した関数で止める。
   */
  animate(advance: (seconds: number) => Viewpoint): () => void {
    let last = performance.now();
    let shown: Viewpoint | null = null;
    this.renderer.setAnimationLoop((now) => {
      const seconds = Math.min((now - last) / 1000, MAX_FRAME_SECONDS);
      last = now;
      const viewpoint = advance(seconds);
      if (!this.arriveAt(viewpoint)) return;
      const resized = this.fitToDisplay();
      // 見える物が変わらない間は描かない。描き続けると、止まっていても GPU を使い切る
      if (viewpoint === shown && !resized && !this.spark.dirty) return;

      shown = viewpoint;
      this.renderer.render(this.scene, this.camera);
    });
    return () => this.renderer.setAnimationLoop(null);
  }

  /** 画面の 1 px が、視点から見た何ラジアンにあたるか。 */
  get radiansPerPixel(): number {
    const halfView = MathUtils.degToRad(FIELD_OF_VIEW) / 2;
    return (2 * Math.tan(halfView)) / this.canvas.clientHeight;
  }

  dispose(): void {
    this.canvas.removeEventListener("webglcontextrestored", this.restore);
    this.spark.dispose();
    this.renderer.dispose();
    // ガベージコレクションを待たずに、GPU のメモリーを解放する
    this.renderer.forceContextLoss();
    this.canvas.remove();
  }

  /**
   * viewpoint から描けるときに true を返す。離れた所へ移った直後は、前の所での
   * 粒の順番のまま描くと崩れて見えるので、並べ直すまで、前の絵を残す。
   */
  private arriveAt(viewpoint: Viewpoint): boolean {
    this.placeCamera(viewpoint);
    const lag = this.spark.sortedCenter.distanceTo(this.camera.position);
    if (lag > MAX_SORT_LAG) this.isArriving = true;
    if (!this.isArriving) return true;
    if (this.spark.sorting) return false;
    if (lag > MAX_SORT_LAG) {
      void this.spark.update({ scene: this.scene, camera: this.camera });
      return false;
    }
    this.isArriving = false;
    return true;
  }

  private placeCamera({ x, y, z, yaw, pitch }: Viewpoint): void {
    this.camera.position.set(x, y, z);
    this.camera.rotation.set(pitch, yaw, 0);
  }

  /** 描く大きさを、表示の大きさに合わせる。変えたときだけ true を返す。 */
  private fitToDisplay(): boolean {
    const { clientWidth, clientHeight } = this.canvas;
    const scale = Math.min(
      window.devicePixelRatio,
      Math.sqrt(MAX_PIXELS / (clientWidth * clientHeight)),
    );
    const width = Math.round(clientWidth * scale);
    const height = Math.round(clientHeight * scale);
    if (this.canvas.width === width && this.canvas.height === height) {
      return false;
    }

    this.renderer.setSize(width, height, false);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
    return true;
  }
}
