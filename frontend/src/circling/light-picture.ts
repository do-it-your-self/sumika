import {
  CustomBlending,
  DoubleSide,
  GLSL3,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  MaxEquation,
  Mesh,
  OneFactor,
  OrthographicCamera,
  PlaneGeometry,
  RawShaderMaterial,
  Scene,
  WebGLRenderer,
} from "three";
import { STROKE_WIDTH, type Stroke } from "../handwriting/strokes";
import { LIGHT_FLOW } from "./light-flow";
import { toLightSegments } from "./light-segments";

/** 線の周りに光がにじむ幅。画面の高さが 1 */
const GLOW_REACH = 0.03;

/** 囲んだ線の光を、container いっぱいの透明な絵に描く。 */
export class LightPicture {
  private readonly renderer = new WebGLRenderer({
    alpha: true,
    antialias: false,
    depth: false,
  });
  private readonly scene = new Scene();
  private readonly camera = new OrthographicCamera();
  private readonly seconds = { value: 0 };
  private readonly aspect = { value: 1 };
  private readonly lines: Mesh<InstancedBufferGeometry, RawShaderMaterial>;

  /** house は、家の絵。同じ細かさで描く */
  constructor(
    container: HTMLElement,
    private readonly house: HTMLCanvasElement,
  ) {
    const { domElement } = this.renderer;
    domElement.className = "size-full";
    container.append(domElement);
    this.lines = new Mesh(
      new InstancedBufferGeometry(),
      lineMaterial({ seconds: this.seconds, aspect: this.aspect }),
    );
    this.lines.frustumCulled = false;
    this.scene.add(this.lines);
  }

  /** 光らせる線を替える。writing は、書いている途中の線。 */
  show(circles: Stroke[], writing: Stroke[]): void {
    const segments = [
      ...circles.flatMap((stroke) => toLightSegments(stroke, false)),
      ...writing.flatMap((stroke) => toLightSegments(stroke, true)),
    ];
    const plane = new PlaneGeometry(2, 2);
    const geometry = new InstancedBufferGeometry();
    geometry.setIndex(plane.index);
    geometry.setAttribute("position", plane.getAttribute("position"));
    const ends = segments.flatMap(({ from, to }) => [...from, ...to]);
    const phases = segments.flatMap((segment) => segment.phases);
    geometry.setAttribute(
      "ends",
      new InstancedBufferAttribute(new Float32Array(ends), 4),
    );
    geometry.setAttribute(
      "phases",
      new InstancedBufferAttribute(new Float32Array(phases), 2),
    );
    geometry.instanceCount = segments.length;
    this.lines.geometry.dispose();
    this.lines.geometry = geometry;
  }

  /** 流れ始めてから seconds 秒の姿を描く。 */
  draw(seconds: number): void {
    const { width, height } = this.house;
    const { domElement } = this.renderer;
    if (domElement.width !== width || domElement.height !== height) {
      this.renderer.setSize(width, height, false);
      this.aspect.value = width / height;
    }
    this.seconds.value = seconds;
    this.renderer.render(this.scene, this.camera);
  }

  dispose(): void {
    this.lines.geometry.dispose();
    this.lines.material.dispose();
    this.renderer.dispose();
    // ガベージコレクションを待たずに、GPU のメモリーを解放する
    this.renderer.forceContextLoss();
    this.renderer.domElement.remove();
  }
}

/** 区間ごとに、にじみまで入る四角を描く。重なる所は明るい方を残し、つなぎ目を見せない。 */
function lineMaterial(uniforms: {
  [name: string]: { value: number };
}): RawShaderMaterial {
  return new RawShaderMaterial({
    glslVersion: GLSL3,
    uniforms,
    vertexShader: `
      in vec3 position;
      in vec4 ends;
      in vec2 phases;
      uniform float aspect;
      out vec2 at;
      flat out vec4 segment;
      flat out vec2 segmentPhases;
      void main() {
        vec2 span = ends.zw - ends.xy;
        vec2 along = vec2(1.0, 0.0);
        if (length(span) > 0.0) along = normalize(span);
        vec2 halfSize = vec2(length(span) / 2.0 + ${GLOW_REACH}, ${GLOW_REACH});
        vec2 corner = position.xy * halfSize;
        at = (ends.xy + ends.zw) / 2.0 + corner.x * along
          + corner.y * vec2(-along.y, along.x);
        segment = ends;
        segmentPhases = phases;
        gl_Position = vec4(at.x * 2.0 / aspect, -at.y * 2.0, 0.0, 1.0);
      }`,
    fragmentShader: `
      precision highp float;
      in vec2 at;
      flat in vec4 segment;
      flat in vec2 segmentPhases;
      out vec4 light;
      ${LIGHT_FLOW}
      void main() {
        vec2 span = segment.zw - segment.xy;
        vec2 gap = at - segment.xy;
        float along = clamp(dot(gap, span) / max(dot(span, span), 1e-12), 0.0, 1.0);
        float away = length(gap - along * span);
        float peak = lightPeak(mix(segmentPhases.x, segmentPhases.y, along));
        float edge = fwidth(at.y) + fwidth(at.x);
        float core = 1.0 - smoothstep(-edge, edge, away - ${STROKE_WIDTH / 2});
        float spread = max(1.0 - away / ${GLOW_REACH}, 0.0);
        float glow = spread * spread * mix(0.45, 0.95, peak);
        vec3 color = lightColor(at);
        vec3 coreColor = mix(color, vec3(1.0), mix(0.2, 0.85, peak));
        light = vec4(mix(color * glow, coreColor, core), mix(glow, 1.0, core));
      }`,
    blending: CustomBlending,
    blendEquation: MaxEquation,
    blendSrc: OneFactor,
    blendDst: OneFactor,
    // 画面の y は下が正なので、四角が裏返る
    side: DoubleSide,
    depthTest: false,
    depthWrite: false,
  });
}
