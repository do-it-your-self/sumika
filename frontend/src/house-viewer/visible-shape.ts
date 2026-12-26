import type { SparkRenderer } from "@sparkjsdev/spark";
import {
  type Camera,
  Color,
  DataTexture,
  DoubleSide,
  GLSL3,
  type Mesh,
  RedFormat,
  type Scene,
  ShaderMaterial,
  type WebGLRenderer,
} from "three";

/** 印のテクスチャの幅。GPU で使える大きさの下限より小さくする */
const MARKS_WIDTH = 2048;
/** 形の絵の、縦の画素数 */
const PICTURE_HEIGHT = 540;
/** これより明るい画素を、選んだ粒とみなす（255 が一番明るい） */
const SEEN = 64;
/** 形の周りに残す、何も無い所の画素数 */
const PADDING = 16;

/** 選んだ粒が、手前の物に隠れずに見えている形。白い所が、選んだ粒。 */
export interface VisibleShape {
  picture: HTMLCanvasElement;
  /** picture が画面のどこにあるか。単位は、ScreenPoint と同じ */
  left: number;
  top: number;
  width: number;
  height: number;
}

/** 選んだ粒を白く、残りを黒く描いて、見えている形を取り出す。 */
export class ShapeCapture {
  private readonly marks = { value: new DataTexture() };
  private readonly material: ShaderMaterial;

  constructor(
    private readonly renderer: WebGLRenderer,
    private readonly spark: SparkRenderer,
  ) {
    const { vertexShader, fragmentShader } = spark.material;
    this.material = new ShaderMaterial({
      glslVersion: GLSL3,
      vertexShader: paintMarked(vertexShader),
      fragmentShader,
      // 値はライブラリが入れるので、同じ入れ物を使う
      uniforms: { ...spark.uniforms, marks: this.marks },
      premultipliedAlpha: true,
      transparent: true,
      side: DoubleSide,
      depthWrite: false,
    });
  }

  /** 画面の絵を書き換えるので、呼んだあとに、家を描き直す。1 つも見えなければ null。 */
  capture(scene: Scene, camera: Camera, splats: number[]): VisibleShape | null {
    this.mark(splats);
    const mesh: Mesh = this.spark;
    const { material } = mesh;
    const { background } = scene;
    mesh.material = this.material;
    scene.background = new Color(0);
    this.renderer.render(scene, camera);
    mesh.material = material;
    scene.background = background;

    const { domElement } = this.renderer;
    const picture = document.createElement("canvas");
    picture.height = PICTURE_HEIGHT;
    picture.width = Math.round(
      (PICTURE_HEIGHT * domElement.width) / domElement.height,
    );
    // WebGL の絵は、描いた直後にしか読めない
    picture
      .getContext("2d", { willReadFrequently: true })
      ?.drawImage(domElement, 0, 0, picture.width, picture.height);
    return trim(picture);
  }

  dispose(): void {
    this.marks.value.dispose();
    this.material.dispose();
  }

  private mark(splats: number[]): void {
    const last = splats.reduce((a, b) => Math.max(a, b), 0);
    const rows = Math.floor(last / MARKS_WIDTH) + 1;
    const marked = new Uint8Array(MARKS_WIDTH * rows);
    for (const splat of splats) marked[splat] = 255;
    this.marks.value.dispose();
    this.marks.value = new DataTexture(marked, MARKS_WIDTH, rows, RedFormat);
    this.marks.value.needsUpdate = true;
  }
}

/** 粒の色を、選んだ粒だけ白に、残りを黒に替えるように、ライブラリのシェーダーを変える。 */
export function paintMarked(vertexShader: string): string {
  const place = `ivec2(int(splatIndex) % ${MARKS_WIDTH}, int(splatIndex) / ${MARKS_WIDTH})`;
  // 大きさの外を読むと 0 になる
  const mark = `vec3(texelFetch(marks, ${place}, 0).r)`;
  return `uniform sampler2D marks;\n${vertexShader.replace("vRgba = rgba;", `vRgba = vec4(${mark}, rgba.a);`)}`;
}

/** 何も写っていない周りを切り落とす。 */
function trim(picture: HTMLCanvasElement): VisibleShape | null {
  const { width, height } = picture;
  const pixels = picture.getContext("2d")?.getImageData(0, 0, width, height);
  if (!pixels) return null;
  let left = width;
  let right = -1;
  let top = height;
  let bottom = -1;
  for (let y = 0; y < height; y += 1) {
    for (let x = 0; x < width; x += 1) {
      if (pixels.data[(y * width + x) * 4] <= SEEN) continue;
      left = Math.min(left, x);
      right = Math.max(right, x);
      top = Math.min(top, y);
      bottom = y;
    }
  }
  if (right < 0) return null;
  left -= PADDING;
  top -= PADDING;
  const trimmed = document.createElement("canvas");
  trimmed.width = right + 1 + PADDING - left;
  trimmed.height = bottom + 1 + PADDING - top;
  trimmed.getContext("2d")?.drawImage(picture, -left, -top);
  return {
    picture: trimmed,
    left: (left - width / 2) / height,
    top: top / height - 0.5,
    width: trimmed.width / height,
    height: trimmed.height / height,
  };
}
