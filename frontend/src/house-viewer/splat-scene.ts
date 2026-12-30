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
  Vector3,
  WebGLRenderer,
  WebGLRenderTarget,
} from "three";
import { OcclusionCulling } from "./occlusion-culling";
import { SightWatch } from "./sight-watch";
import { type StickyNote, StickyNotes } from "./sticky-notes";
import { type ThinnedSplats, thinSplats } from "./thin-splats";
import { tintSplats } from "./tint-splats";
import { ViewCulling } from "./view-culling";
import type { Viewpoint } from "./viewpoint";
import { ShapeCapture, type VisibleShape } from "./visible-shape";
import { type CoveringSplat, findVisibleSurface } from "./visible-surface";

/** false にすると、視界の外の粒も GPU に渡す。描き方に問題が出たときに切る */
const USES_VIEW_CULLING = true;
/** false にすると、隠れた粒も塗る、ライブラリのもとの描き方になる。問題が出たときに切る */
const USES_OCCLUSION_CULLING = true;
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
/** 点が見えるかを調べるときに、点の周りを描く広さ（度）と、縦と横の画素数 */
const SIGHT_ANGLE = 0.5;
const SIGHT_PIXELS = 4;
/** 画面のすぐ外の点も調べる広さ。画面の高さが 1。点に付けて出す物が、画面に入ることがある */
const SIGHT_MARGIN = 0.2;
/** 点のある表面そのものを、手前を遮る物とみなさないために空ける長さ（メートル） */
const SURFACE_DEPTH = 0.2;
/** 手前がこれより濃く隠れていたら、見えないとみなす */
const HIDDEN_ALPHA = 0.5;
/** これより遠い付箋には、影を付けない（メートル）。離れると見分けられない */
const SHADOW_DISTANCE = 6;
/** 光らせる色。木や壁に多い暖かい色に紛れない水色 */
const HIGHLIGHT_COLOR = new Color(0.1, 0.85, 1);

/** 画面の上の位置。中央が 0、画面の高さが 1 で、y は下が正。 */
export type ScreenPoint = [x: number, y: number];
/** 家の中の位置。長さはメートル、y が上。 */
export type HousePoint = [x: number, y: number, z: number];

/** 画面に見えている、家の表面。 */
export interface VisibleSurface {
  point: HousePoint;
  /** 表面までの間に光線を遮った粒。番号は、家のファイルでの並び順 */
  splats: CoveringSplat[];
}

/** 家の Splat を、渡された視点から描く。 */
export class SplatScene {
  readonly canvas: HTMLCanvasElement;
  private readonly renderer: WebGLRenderer;
  private readonly spark: SparkRenderer;
  private readonly scene = new Scene();
  private shown?: Viewpoint;
  /** 視点が同じでも、描き直す。spark.dirty は、点が見えるかを調べる描画でも消えるので、使えない */
  private isStale = false;
  private readonly drawListeners = new Set<() => void>();
  // 5 cm 先から 100 m 先までを描く
  private readonly camera = new PerspectiveCamera(FIELD_OF_VIEW, 1, 0.05, 100);
  private readonly sightTarget = new WebGLRenderTarget(
    SIGHT_PIXELS,
    SIGHT_PIXELS,
    { depthBuffer: false },
  );
  private readonly sightWatch = new SightWatch((point) =>
    this.isVisible(point),
  );
  private readonly viewCulling: ViewCulling;
  private readonly occlusionCulling: OcclusionCulling;
  private readonly shapeCapture: ShapeCapture;
  private readonly stickyNotes = new StickyNotes();
  private stopWatchingNotes: (() => void)[] = [];
  private house?: SplatMesh;
  /** 描く粒。数の上限より多い家では、減らしてある */
  private drawn?: ThinnedSplats;
  private allSplats?: PackedSplats;
  /** 描く粒の数の上限。選び直している間は、これから描く方 */
  private limit = 0;
  private switching?: Promise<void>;
  private highlighted: number[] = [];
  private restoreColors?: () => void;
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
      // 粒は透明な所から重ね、背景は最後に足す。setClearAlpha で決めると、GPU のリセットで消える
      alpha: true,
    });
    this.canvas = this.renderer.domElement;
    this.canvas.className = "size-full";
    container.append(this.canvas);

    this.spark = new SparkRenderer({
      renderer: this.renderer,
      maxStdDev: MAX_STD_DEV,
    });
    this.scene.add(this.spark, this.stickyNotes.group);
    this.viewCulling = new ViewCulling(this.spark, this.camera);
    const { backgroundColor } = getComputedStyle(container);
    this.scene.background = new Color(backgroundColor);
    this.occlusionCulling = new OcclusionCulling(
      this.renderer,
      this.spark,
      this.scene.background,
    );
    this.shapeCapture = new ShapeCapture(this.renderer, this.spark);
    // 左右の向きを決めてから、上下に傾ける
    this.camera.rotation.order = "YXZ";
    this.canvas.addEventListener("webglcontextrestored", this.restore);
  }

  /** 家のファイル（SOG 形式）を展開し、多くても maxSplats 粒で、start から見た姿を描く。 */
  async load(
    fileBytes: ArrayBuffer,
    start: Viewpoint,
    maxSplats: number,
  ): Promise<void> {
    const allSplats = new PackedSplats({
      fileBytes,
      fileType: SplatFileType.PCSOGSZIP,
    });
    await allSplats.initialized;
    this.allSplats = allSplats;
    this.limit = maxSplats;
    this.placeHouse(allSplats);

    // 粒を奥から順に並べ終えてから描き、崩れた姿を見せない
    this.placeCamera(start);
    await this.spark.update({ scene: this.scene, camera: this.camera });
    if (USES_VIEW_CULLING) this.viewCulling.start();
    this.fitToDisplay();
    this.draw();
    this.shown = start;
  }

  /** 描く粒の数の上限。 */
  get maxSplats(): number {
    return this.limit;
  }

  /**
   * 描く粒を、多くても maxSplats 粒に選び直す。並べ終えるまでは前の姿を描き続け、
   * 新しい姿を描いたら終わる。途中でまた呼ぶと、最後の値になったときに、どちらも終わる。
   */
  limitSplats(maxSplats: number): Promise<void> {
    this.limit = maxSplats;
    this.switching ??= this.switchHouse().finally(() => {
      this.switching = undefined;
    });
    return this.switching;
  }

  /** 家のファイルでの番号で選んだ粒を光らせる。返した関数で、元の色に戻す。 */
  highlight(splats: number[]): () => void {
    const change = (highlighted: number[]) => {
      this.restoreColors?.();
      this.highlighted = highlighted;
      this.tint();
      this.house?.updateVersion();
      this.spark.setDirty();
    };
    change(splats);
    return () => change([]);
  }

  /** 家の表面に貼った付箋を、notes に貼り替える。それぞれの真ん中の位置を、番号ごとに返す。 */
  stick(notes: StickyNote[]): Map<number, HousePoint> {
    for (const stop of this.stopWatchingNotes) stop();
    const stuck = this.stickyNotes.place(notes, this.splats);
    this.stopWatchingNotes = stuck.map(({ center, showShadow }) =>
      this.watchSight(center, SHADOW_DISTANCE, (isVisible) => {
        showShadow(isVisible);
        this.isStale = true;
      }),
    );
    this.isStale = true;
    return new Map(stuck.map(({ id, center }) => [id, center]));
  }

  /** 貼ってある付箋の紙に、中身を書く。face は、透明な紙に描いたもの。 */
  writeOnNote(id: number, face: HTMLCanvasElement): void {
    this.stickyNotes.write(id, face);
    this.isStale = true;
  }

  /** 付箋 1 枚の縁を、黒い線で強調する。null なら、どれも強調しない。 */
  outlineNote(id: number | null): void {
    this.stickyNotes.outline(id);
    this.isStale = true;
  }

  /**
   * advance を毎フレーム呼び、返ってきた視点から描く。advance には、前のフレーム
   * からの秒数を渡す。返した関数で止める。
   */
  animate(advance: (seconds: number) => Viewpoint): () => void {
    let last = performance.now();
    this.renderer.setAnimationLoop((now) => {
      const seconds = Math.min((now - last) / 1000, MAX_FRAME_SECONDS);
      last = now;
      const viewpoint = advance(seconds);
      if (!this.arriveAt(viewpoint)) return;
      const resized = this.fitToDisplay();
      this.sightWatch.update(viewpoint, now);
      // 見える物が変わらない間は描かない。描き続けると、止まっていても GPU を使い切る
      const isSame = viewpoint === this.shown && !resized;
      if (isSame && !this.spark.dirty && !this.isStale) return;

      this.shown = viewpoint;
      this.isStale = false;
      this.draw();
      for (const listener of this.drawListeners) listener();
    });
    return () => this.renderer.setAnimationLoop(null);
  }

  /** 画面の 1 px が、視点から見た何ラジアンにあたるか。 */
  get radiansPerPixel(): number {
    const halfView = MathUtils.degToRad(FIELD_OF_VIEW) / 2;
    return (2 * Math.tan(halfView)) / this.canvas.clientHeight;
  }

  /** 今、描いている視点。 */
  get viewpoint(): Viewpoint {
    if (!this.shown) throw new Error("家をまだ描いていません");
    return this.shown;
  }

  /** 家のすべての粒。描く数を減らしていても、床や表面を探す答えは変わらない。 */
  get splats(): PackedSplats {
    if (!this.allSplats) throw new Error("家をまだ読み込んでいません");
    return this.allSplats;
  }

  /** listener を、すぐに 1 度と、描き直すたびに呼ぶ。返した関数で止める。 */
  onDraw(listener: () => void): () => void {
    this.drawListeners.add(listener);
    listener();
    return () => this.drawListeners.delete(listener);
  }

  /**
   * 画面の上の位置に見えている、家の表面。先に並べた位置を優先し、空のように、
   * どの位置にも何も無ければ null。
   */
  findSurface(points: ScreenPoint[]): VisibleSurface | null {
    if (!this.allSplats) return null;
    const origin = this.camera.position;
    const directions = points.map(([x, y]) =>
      new Vector3((x * 2) / this.camera.aspect, -y * 2, 0.5)
        .unproject(this.camera)
        .sub(origin)
        .normalize(),
    );
    const seen = findVisibleSurface(this.allSplats, origin, directions);
    if (!seen) return null;
    return { point: seen.point.toArray(), splats: seen.splats };
  }

  /** 家の中の位置が、画面のどこに、何 m 先に見えるか。後ろにあれば null。 */
  locate(point: HousePoint): { at: ScreenPoint; distance: number } | null {
    const position = new Vector3(...point);
    const distance = position.distanceTo(this.camera.position);
    const { x, y, z } = position.project(this.camera);
    if (z > 1) return null;
    return { at: [(x * this.camera.aspect) / 2, -y / 2], distance };
  }

  /**
   * point が画面かそのすぐ外で、maxDistance m 以内にある間、手前の壁などに隠れずに見えるかを、
   * 動くたびに調べて onChange で知らせる。返した関数で止める。
   */
  watchSight(
    point: HousePoint,
    maxDistance: number,
    onChange: (isVisible: boolean) => void,
  ): () => void {
    const needsCheck = () => this.isNearScreen(point, maxDistance);
    return this.sightWatch.add(point, needsCheck, onChange);
  }

  /** 今の画面を、縦 height px に縮めた絵にする。width を渡さなければ、縦横比は画面のまま。 */
  capture(
    height: number,
    width = Math.round(height * this.camera.aspect),
  ): HTMLCanvasElement {
    const picture = document.createElement("canvas");
    picture.height = height;
    picture.width = width;
    // WebGL の絵は、描いた直後にしか読めない
    this.draw();
    picture
      .getContext("2d")
      ?.drawImage(this.canvas, 0, 0, picture.width, picture.height);
    return picture;
  }

  /** 家のファイルでの番号で選んだ粒が、今の画面で見えている形。1 つも見えなければ null。 */
  async captureShape(splats: number[]): Promise<VisibleShape | null> {
    // 粒を選び直している間は、番号と、描いている粒が合わない
    await this.switching;
    const { drawn, scene, camera } = this;
    const shown = this.spark.display.mapping.find(
      ({ node }) => node === this.house,
    );
    if (!drawn || !shown) return null;
    const chosen = drawn.findKept(splats).map((splat) => splat + shown.base);
    // 選んだ粒の形だけを取り出すので、付箋は写さない
    this.stickyNotes.group.visible = false;
    const shape = this.shapeCapture.capture(scene, camera, chosen);
    this.stickyNotes.group.visible = true;
    this.draw();
    return shape;
  }

  dispose(): void {
    this.canvas.removeEventListener("webglcontextrestored", this.restore);
    this.sightTarget.dispose();
    this.viewCulling.dispose();
    this.occlusionCulling.dispose();
    this.shapeCapture.dispose();
    this.stickyNotes.dispose();
    this.spark.dispose();
    this.renderer.dispose();
    // ガベージコレクションを待たずに、GPU のメモリーを解放する
    this.renderer.forceContextLoss();
    this.canvas.remove();
  }

  private async switchHouse(): Promise<void> {
    const { allSplats } = this;
    if (!allSplats) return;
    let limit: number | undefined;
    while (limit !== this.limit) {
      limit = this.limit;
      const { house: before } = this;
      this.placeHouse(allSplats);
      this.spark.setDirty();
      await this.untilDrawn(this.house);
      // 並べ終えるまでは、前の粒も使う
      before?.dispose();
    }
  }

  /** 描く粒を選び、前の家と置き換える。 */
  private placeHouse(allSplats: PackedSplats): void {
    // 光らせた色を、もとの色として写さないようにする
    this.restoreColors?.();
    // LoD は使わない。粒の番号が付け直され、どの粒がどの物かが分からなくなる
    this.drawn = thinSplats(allSplats, this.limit);
    this.tint();
    this.house?.removeFromParent();
    // SplatMesh に fileBytes を渡すと、表示している間も、使い終えた中身を持ち続ける
    this.house = new SplatMesh({ packedSplats: this.drawn.splats });
    this.scene.add(this.house);
  }

  /** ライブラリが house の粒を並べ終え、描く粒を入れ替えて、画面に描くまで待つ。 */
  private untilDrawn(house: SplatMesh | undefined): Promise<void> {
    return new Promise((resolve) => {
      const check = () => {
        const { mapping } = this.spark.display;
        if (!mapping.some(({ node }) => node === house)) return;
        this.drawListeners.delete(check);
        resolve();
      };
      this.drawListeners.add(check);
    });
  }

  private tint(): void {
    const { drawn, highlighted } = this;
    if (!drawn) return;
    this.restoreColors = tintSplats(
      drawn.splats,
      drawn.findKept(highlighted),
      HIGHLIGHT_COLOR,
    );
  }

  private draw(): void {
    const { scene, camera } = this;
    if (USES_OCCLUSION_CULLING) this.occlusionCulling.draw(scene, camera);
    else this.renderer.render(scene, camera);
  }

  private isNearScreen(point: HousePoint, maxDistance: number): boolean {
    const seen = this.locate(point);
    if (!seen || seen.distance > maxDistance) return false;
    const [x, y] = seen.at;
    return (
      Math.abs(x) <= this.camera.aspect / 2 + SIGHT_MARGIN &&
      Math.abs(y) <= 0.5 + SIGHT_MARGIN
    );
  }

  /** 視点から point の手前までにある粒だけを、point の周りだけ描き、どれだけ隠れたかを見る。 */
  private async isVisible(point: HousePoint): Promise<boolean> {
    const target = new Vector3(...point);
    const distance = target.distanceTo(this.camera.position) - SURFACE_DEPTH;
    if (distance <= this.camera.near) return true;
    const sight = new PerspectiveCamera(
      SIGHT_ANGLE,
      1,
      this.camera.near,
      distance,
    );
    sight.position.copy(this.camera.position);
    sight.lookAt(target);

    const { autoUpdate, clipXY } = this.spark;
    // 画面を描くための粒の順番を、この向きに並べ直させない
    this.spark.autoUpdate = false;
    // 中心が狭い画角の外にある大きな粒も描く
    this.spark.clipXY = Number.MAX_VALUE;
    this.renderer.setRenderTarget(this.sightTarget);
    this.renderer.render(this.spark, sight);
    this.renderer.setRenderTarget(null);
    this.spark.autoUpdate = autoUpdate;
    this.spark.clipXY = clipXY;

    const pixels = new Uint8Array(SIGHT_PIXELS * SIGHT_PIXELS * 4);
    await this.renderer.readRenderTargetPixelsAsync(
      this.sightTarget,
      0,
      0,
      SIGHT_PIXELS,
      SIGHT_PIXELS,
      pixels,
    );
    const alphas = pixels.filter((_, index) => index % 4 === 3);
    const total = alphas.reduce((sum, alpha) => sum + alpha, 0);
    return total / alphas.length / 255 < HIDDEN_ALPHA;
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
