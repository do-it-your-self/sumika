import type { PackedSplats } from "@sparkjsdev/spark";
import {
  CanvasTexture,
  Color,
  CustomBlending,
  DataTexture,
  DoubleSide,
  Float32BufferAttribute,
  Group,
  LessEqualDepth,
  Matrix4,
  Mesh,
  OneFactor,
  OneMinusDstAlphaFactor,
  PlaneGeometry,
  Quaternion,
  ShaderMaterial,
  Vector3,
} from "three";
import type { HousePoint } from "./splat-scene";
import { STICKY_HEIGHT, STICKY_WIDTH } from "./sticky-size";
import { findSurfaceShapes, type SurfaceShape } from "./surface-shape";

/** 表面の粒に埋もれないように、一番手前の粒からさらに浮かせる長さ（m） */
const LIFT = 0.006;
/** のりの付いた、上の端の帯が始まる高さ。付箋の下の端が 0、上の端が 1 */
const GLUE = 0.87;
/** 反った下の端が、表面から離れる長さ（m） */
const CURL = 0.04;
/** 同じ所に貼った付箋を、中身が隠れないように並べる間隔。付箋の幅と高さが 1 */
const PITCH = 1.08;
/** 並べる列の数。これより多ければ、下の段に貼る */
const COLUMNS = 3;
/** 影を落とす広さ。付箋の幅と高さが 1 */
const SHADOW_SIZE = 1.3;
/** 床や机のように、上か下を向いた面とみなす、向きの上下の成分 */
const LEVEL = 0.8;

/** 家の表面に貼る付箋 */
export interface StickyNote {
  id: number;
  /** 貼る所 */
  point: HousePoint;
  /** 貼った人の目の位置 */
  seenFrom: { x: number; y: number; z: number };
  color: string;
}

/** 貼った付箋 */
export interface StuckNote {
  id: number;
  /** 付箋の真ん中 */
  center: HousePoint;
  /** 影を付けるか決める。影は手前の粒より先に重なるので、隠れている付箋には付けない */
  showShadow: (isShown: boolean) => void;
}

/**
 * 家の表面に貼った付箋。粒は手前から重ねて描くので、付箋は 2 度に分けて描く。
 * 先に奥行きだけを書いて、付箋より奥の粒を塗らせず、粒を重ね終えてから、
 * 手前の粒に隠れていない分だけ色を足す。粒を奥から描く、ライブラリのもとの描き方では映らない。
 */
export class StickyNotes {
  readonly group = new Group();
  private readonly geometry = createPaper();
  /** 紙の色と中身を塗る材質。付箋の番号ごと */
  private readonly paints = new Map<number, ShaderMaterial>();
  /** 紙に書いた中身。付箋の番号ごと */
  private readonly faces = new Map<number, CanvasTexture>();
  private readonly blank = createBlank();
  private readonly depthOnly = new ShaderMaterial({
    vertexShader: PAPER_VERTEX,
    fragmentShader: "void main() {}",
    side: DoubleSide,
    colorWrite: false,
  });
  private readonly shadowGeometry = new PlaneGeometry(
    STICKY_WIDTH * SHADOW_SIZE,
    STICKY_HEIGHT * SHADOW_SIZE,
  );
  private readonly shadow = createShadow();
  /** 面の形を調べるには、すべての粒を見る。場所が同じ間は、前の答えを使う */
  private readonly shapes = new Map<string, SurfaceShape>();

  /** 付箋を貼り替える。 */
  place(notes: StickyNote[], splats: PackedSplats): StuckNote[] {
    this.clear();
    this.findShapes(notes, splats);
    const placed: Vector3[] = [];
    return notes.map((note) => {
      const point = new Vector3(...note.point);
      const overlapping = placed.filter(
        (other) => other.distanceTo(point) < STICKY_WIDTH,
      ).length;
      placed.push(point);
      return this.stick(note, overlapping);
    });
  }

  /** 付箋の紙に、中身を書く。face は、透明な紙に描いたもの。 */
  write(id: number, face: HTMLCanvasElement): void {
    const paint = this.paints.get(id);
    if (!paint) return;
    this.faces.get(id)?.dispose();
    const texture = new CanvasTexture(face);
    texture.premultiplyAlpha = true;
    // 斜めから見ても、文字をぼやけさせない
    texture.anisotropy = 8;
    this.faces.set(id, texture);
    paint.uniforms.face.value = texture;
  }

  /** 1 枚の縁を、黒い線で強調する。null なら、どれも強調しない。 */
  outline(id: number | null): void {
    for (const [other, { uniforms }] of this.paints) {
      uniforms.isOutlined.value = other === id;
    }
  }

  dispose(): void {
    this.clear();
    this.blank.dispose();
    this.geometry.dispose();
    this.depthOnly.dispose();
    this.shadowGeometry.dispose();
    this.shadow.dispose();
  }

  private clear(): void {
    for (const paint of this.paints.values()) paint.dispose();
    for (const face of this.faces.values()) face.dispose();
    this.paints.clear();
    this.faces.clear();
    this.group.clear();
  }

  private findShapes(notes: StickyNote[], splats: PackedSplats): void {
    const unknown = notes.filter(({ point }) => !this.shapes.has(`${point}`));
    const spots = unknown.map(({ point, seenFrom: { x, y, z } }) => ({
      point: new Vector3(...point),
      seenFrom: new Vector3(x, y, z),
    }));
    for (const [i, shape] of findSurfaceShapes(splats, spots).entries()) {
      this.shapes.set(`${unknown[i].point}`, shape);
    }
  }

  /** 1 枚を貼る。同じ所に貼ってあれば、その右か下に並べる。 */
  private stick(note: StickyNote, overlapping: number): StuckNote {
    const { x, y, z } = note.seenFrom;
    const center = new Vector3(...note.point);
    const shape = this.shapes.get(`${note.point}`);
    if (!shape) throw new Error("付箋を貼る面を、まだ調べていません");
    const { normal, height } = shape;
    const facing = faceOf(normal, center.clone().sub(new Vector3(x, y, z)));
    const right = new Vector3(1, 0, 0).applyQuaternion(facing);
    const up = new Vector3(0, 1, 0).applyQuaternion(facing);
    const column = overlapping % COLUMNS;
    const row = Math.floor(overlapping / COLUMNS);
    center
      .addScaledVector(normal, height + LIFT + overlapping * 0.004)
      .addScaledVector(right, column * PITCH * STICKY_WIDTH)
      .addScaledVector(up, -row * PITCH * STICKY_HEIGHT);
    // 手で貼ったように、1 枚ずつ少し傾ける
    const tilt = (((note.id * 7) % 11) - 5) * 0.016;
    facing.multiply(new Quaternion().setFromAxisAngle(FORWARD, tilt));

    const paint = createPaint(note.color, this.blank);
    this.paints.set(note.id, paint);
    const shadow = new Mesh(this.shadowGeometry, this.shadow);
    // 奥行き、影、家の粒、紙の色の順に描く
    for (const [mesh, order] of [
      [new Mesh(this.geometry, this.depthOnly), -2],
      [shadow, -1],
      [new Mesh(this.geometry, paint), 1],
    ] as const) {
      mesh.position.copy(center);
      mesh.quaternion.copy(facing);
      mesh.renderOrder = order;
      this.group.add(mesh);
    }
    // 上から当たる光の影なので、紙のすぐ後ろの、少し下にずれた所に落とす
    shadow.position.addScaledVector(normal, -0.002).addScaledVector(up, -0.015);
    shadow.visible = false;
    return {
      id: note.id,
      center: center.toArray(),
      showShadow: (isShown) => {
        shadow.visible = isShown;
      },
    };
  }
}

const FORWARD = new Vector3(0, 0, 1);

/** 紙の表を normal に向け、上の端を上にする向き。床や机では、見る人から遠い方を上にする。 */
export function faceOf(normal: Vector3, away: Vector3): Quaternion {
  let up = new Vector3(0, 1, 0);
  if (Math.abs(normal.y) > LEVEL) up = away.clone();
  up.addScaledVector(normal, -up.dot(normal)).normalize();
  const right = up.clone().cross(normal);
  return new Quaternion().setFromRotationMatrix(
    new Matrix4().makeBasis(right, up, normal),
  );
}

/** 上の端が貼り付き、下へ行くほど反って浮く紙。右下の角は、さらに少しめくれる。 */
export function createPaper(): PlaneGeometry {
  const paper = new PlaneGeometry(STICKY_WIDTH, STICKY_HEIGHT, 8, 16);
  const { position, uv, normal } = paper.attributes;
  for (let i = 0; i < position.count; i += 1) {
    const loose = Math.max(0, (GLUE - uv.getY(i)) / GLUE);
    const corner = 1 + 0.5 * uv.getX(i) ** 3;
    position.setZ(i, loose ** 2 * corner * CURL);
  }
  paper.computeVertexNormals();
  // 家には明かりが無いので、上から当たる光の濃さを、形から決めておく
  const light = new Vector3(-0.3, 0.7, 0.65).normalize();
  const shades = Array.from({ length: position.count }, (_, i) => {
    const facing = new Vector3().fromBufferAttribute(normal, i).dot(light);
    return 0.8 + 0.22 * Math.max(0, facing);
  });
  paper.setAttribute("shade", new Float32BufferAttribute(shades, 1));
  return paper;
}

/** 先に重ねた手前の物の、透けている分にだけ、色を足す設定 */
const BEHIND_FRONT = {
  depthWrite: false,
  depthFunc: LessEqualDepth,
  premultipliedAlpha: true,
  blending: CustomBlending,
  blendSrc: OneMinusDstAlphaFactor,
  blendDst: OneFactor,
} as const;

const PAPER_VERTEX = `
  attribute float shade;
  varying float vShade;
  varying vec2 vUv;
  void main() {
    vShade = shade;
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }`;

/** 何も書いていない、透明な紙。 */
function createBlank(): DataTexture {
  const blank = new DataTexture(new Uint8Array(4), 1, 1);
  blank.needsUpdate = true;
  return blank;
}

/** 色の付いた紙に、中身を重ねた面。 */
function createPaint(color: string, blank: DataTexture): ShaderMaterial {
  return new ShaderMaterial({
    // 粒と同じく、画面の色のまま重ねる
    uniforms: {
      paper: { value: new Color(color).convertLinearToSRGB() },
      face: { value: blank },
      isOutlined: { value: false },
    },
    vertexShader: PAPER_VERTEX,
    fragmentShader: `
      uniform vec3 paper;
      uniform sampler2D face;
      uniform bool isOutlined;
      varying float vShade;
      varying vec2 vUv;
      void main() {
        // のりの付いた上の端は、少し暗い
        vec3 color = paper * mix(1.0, 0.96, smoothstep(${GLUE - 0.01}, ${GLUE + 0.01}, vUv.y));
        vec4 ink = texture2D(face, vUv);
        // 反った下の端から見える裏には、何も書いていない
        if (gl_FrontFacing) color = color * (1.0 - ink.a) + ink.rgb;
        else color *= 0.7;
        color *= vShade;
        // 縁の線は 4 mm。離れても見えるように、画面の 4 画素よりは細くしない
        vec2 edge = min(vUv, 1.0 - vUv);
        vec2 line = max(0.004 / vec2(${STICKY_WIDTH}, ${STICKY_HEIGHT}), fwidth(vUv) * 4.0);
        if (isOutlined && any(lessThan(edge, line))) color = vec3(0.0);
        gl_FragColor = vec4(color, 1.0);
      }`,
    side: DoubleSide,
    ...BEHIND_FRONT,
  });
}

/** 紙の周りにぼける影。粒より先に重ねて、後ろの壁などを暗くする。 */
function createShadow(): ShaderMaterial {
  return new ShaderMaterial({
    vertexShader: `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: `
      varying vec2 vUv;
      void main() {
        vec2 edge = smoothstep(0.0, 0.24, min(vUv, 1.0 - vUv));
        gl_FragColor = vec4(0.0, 0.0, 0.0, 0.5 * edge.x * edge.y);
      }`,
    ...BEHIND_FRONT,
  });
}
