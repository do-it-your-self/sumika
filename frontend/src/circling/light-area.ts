import {
  CanvasTexture,
  CustomBlending,
  DoubleSide,
  GLSL3,
  MaxEquation,
  Mesh,
  OneFactor,
  PlaneGeometry,
  RawShaderMaterial,
} from "three";
import { boundsOf, type Stroke, toPath } from "../handwriting/strokes";
import type { VisibleShape } from "../house-viewer/visible-shape";
import { LIGHT_FLOW } from "./light-flow";

/** 囲みの中の絵の、長い方の画素数。縁は線の光に隠れるので、粗くてよい */
const INSIDE_PIXELS = 256;
/** 現れるまでの秒数 */
export const APPEARING_SECONDS = 0.6;

/** 面の光らせ方。濃さは、1 で後ろが見えなくなる。 */
export interface AreaLook {
  /** いつもの濃さ */
  base: number;
  /** 光沢が通る所で足す濃さ */
  sheen: number;
  /** 縁で足す濃さ */
  rim: number;
}

/** 囲んだ線の内側。中の物が見えるように、薄くする */
export const INSIDE_LOOK: AreaLook = { base: 0.08, sheen: 0.3, rim: 0 };
/** 囲んだ物。囲みの内側より濃くする */
export const OBJECT_LOOK: AreaLook = { base: 0.34, sheen: 0.3, rim: 0.5 };

/** 白い所を光らせる面。startsAt は、現れ始める時刻（流れの秒数）。 */
export function createLightArea(
  shape: VisibleShape,
  { base, sheen, rim }: AreaLook,
  startsAt: number,
  uniforms: { [name: string]: { value: number } },
): Mesh<PlaneGeometry, RawShaderMaterial> {
  const { left, top, width, height } = shape;
  const material = new RawShaderMaterial({
    glslVersion: GLSL3,
    uniforms: {
      ...uniforms,
      shape: { value: new CanvasTexture(shape.picture) },
      box: { value: [left, top, width, height] },
      look: { value: [base, sheen, rim] },
      startsAt: { value: startsAt },
    },
    vertexShader: `
      in vec2 uv;
      uniform vec4 box;
      uniform float aspect;
      out vec2 at;
      out vec2 onShape;
      void main() {
        onShape = uv;
        at = box.xy + vec2(uv.x, 1.0 - uv.y) * box.zw;
        gl_Position = vec4(at.x * 2.0 / aspect, -at.y * 2.0, 0.0, 1.0);
      }`,
    fragmentShader: `
      precision highp float;
      in vec2 at;
      in vec2 onShape;
      uniform sampler2D shape;
      uniform vec4 box;
      uniform vec3 look;
      uniform float startsAt;
      out vec4 light;
      ${LIGHT_FLOW}
      float inside(vec2 offset) {
        return smoothstep(0.3, 0.7, texture(shape, onShape + offset / box.zw).r);
      }
      void main() {
        float here = inside(vec2(0.0));
        // 周りがどれだけ形の中かで、縁を見つける
        float around = 0.0;
        for (int i = 0; i < 8; i += 1) {
          float angle = float(i) * 0.7853982;
          around += inside(0.008 * vec2(cos(angle), sin(angle))) / 8.0;
        }
        float rim = mix(around * 0.6, (1.0 - around) * 1.6, here);
        float sheen = lightSheen(at);
        float strength = here * (look.x + look.y * sheen) + look.z * min(rim, 1.0);
        strength *= smoothstep(0.0, ${APPEARING_SECONDS}, seconds - startsAt);
        light = vec4(mix(lightColor(at), vec3(1.0), 0.15 + 0.35 * sheen), 1.0) * strength;
      }`,
    // 線と重なる所は、明るい方を残す
    blending: CustomBlending,
    blendEquation: MaxEquation,
    blendSrc: OneFactor,
    blendDst: OneFactor,
    // 画面の y は下が正なので、四角が裏返る
    side: DoubleSide,
    depthTest: false,
    depthWrite: false,
  });
  const area = new Mesh(new PlaneGeometry(), material);
  area.frustumCulled = false;
  return area;
}

/** 線で囲んだ中の形。始まりと終わりが離れた線は、まっすぐつないだ中とみなす。 */
export function shapeInside(line: Stroke): VisibleShape {
  const bounds = boundsOf([line]);
  const scale = INSIDE_PIXELS / Math.max(bounds.width, bounds.height);
  const picture = document.createElement("canvas");
  picture.width = Math.max(Math.round(bounds.width * scale), 1);
  picture.height = Math.max(Math.round(bounds.height * scale), 1);
  const context = picture.getContext("2d");
  if (context) {
    context.scale(scale, scale);
    context.translate(-bounds.left, -bounds.top);
    context.fillStyle = "white";
    context.fill(new Path2D(toPath([line])));
  }
  return { picture, ...bounds };
}
