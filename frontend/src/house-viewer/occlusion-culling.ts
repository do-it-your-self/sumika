import type { SparkRenderer } from "@sparkjsdev/spark";
import {
  type Camera,
  type Color,
  CustomBlending,
  DepthTexture,
  DoubleSide,
  GLSL3,
  type InstancedBufferGeometry,
  LessDepth,
  type Mesh,
  NearestFilter,
  NoBlending,
  OneFactor,
  OneMinusDstAlphaFactor,
  RawShaderMaterial,
  type Scene,
  ShaderMaterial,
  Vector2,
  type WebGLRenderer,
  WebGLRenderTarget,
} from "three";
import { FullScreenQuad } from "three/addons/postprocessing/Pass.js";

/** 粒を何回に分けて描くか。回の間に、奥が見えなくなった画素を調べる */
const STEPS = 8;
/** これより濃く埋まった画素は、奥が見えないとみなす */
const FULL_ALPHA = 0.99;

/**
 * 粒を手前から描き、壁などで埋まった画素には、奥の粒を塗らない。ふつうの描き方では、
 * 奥から順に重ねるので、壁に隠れて見えなくなる粒もすべて塗る。
 */
export class OcclusionCulling {
  private readonly depth = new DepthTexture(1, 1);
  /** 手前から重ねた途中の絵 */
  private readonly picture = new WebGLRenderTarget(1, 1, {
    minFilter: NearestFilter,
    magFilter: NearestFilter,
    depthTexture: this.depth,
  });
  /** picture を見ながら奥行きを書くための、奥行きだけが同じ描き先 */
  private readonly depthOnly = new WebGLRenderTarget(1, 1, {
    depthTexture: this.depth,
  });
  private readonly fromFront: ShaderMaterial;
  private readonly nearestSlot = { value: 0 };
  private readonly closing: FullScreenQuad;
  private readonly finishing: FullScreenQuad;

  constructor(
    private readonly renderer: WebGLRenderer,
    private readonly spark: SparkRenderer,
    background: Color,
  ) {
    this.fromFront = new ShaderMaterial({
      glslVersion: GLSL3,
      vertexShader: countFromNearest(spark.material.vertexShader),
      fragmentShader: spark.material.fragmentShader,
      // 値はライブラリが入れるので、同じ入れ物を使う
      uniforms: { ...spark.uniforms, nearestSlot: this.nearestSlot },
      premultipliedAlpha: true,
      side: DoubleSide,
      depthFunc: LessDepth,
      depthWrite: false,
      // 先に塗った手前の色の、透けている分にだけ、奥の色を足す
      blending: CustomBlending,
      blendSrc: OneMinusDstAlphaFactor,
      blendDst: OneFactor,
    });
    const picture = { value: this.picture.texture };
    this.closing = new FullScreenQuad(closeFullPixels(picture));
    this.finishing = new FullScreenQuad(
      putOnBackground(picture, background.clone().convertLinearToSRGB()),
    );

    let splatCount = 0;
    const geometry = spark.geometry as InstancedBufferGeometry;
    const selectStep = (step: number) => {
      const start = Math.round((splatCount * step) / STEPS);
      const end = Math.round((splatCount * (step + 1)) / STEPS);
      this.nearestSlot.value = splatCount - 1 - start;
      this.fromFront.uniformsNeedUpdate = true;
      geometry.instanceCount = end - start;
    };
    this.fromFront.onBeforeRender = () => {
      splatCount = geometry.instanceCount;
      // 画面ではない所へ描くと、ライブラリは画面用の色にしない。画面と同じ色で重ねる
      spark.uniforms.encodeLinear.value = false;
      selectStep(0);
    };
    spark.onAfterRender = (_, scene, camera, geometry, material) => {
      if (material !== this.fromFront) return;
      // 途中の絵と奥行きを残したまま、描き足していく
      renderer.autoClear = false;
      for (let step = 1; step < STEPS; step += 1) {
        renderer.setRenderTarget(this.depthOnly);
        this.closing.render(renderer);
        renderer.setRenderTarget(this.picture);
        selectStep(step);
        renderer.renderBufferDirect(
          camera,
          scene as Scene,
          geometry,
          material,
          spark,
          { start: 0, count: Infinity },
        );
      }
      renderer.autoClear = true;
    };
  }

  /** scene の家を、camera から見た姿で画面に描く。 */
  draw(scene: Scene, camera: Camera): void {
    const { renderer, picture, depthOnly } = this;
    const { x, y } = renderer.getDrawingBufferSize(new Vector2());
    picture.setSize(x, y);
    depthOnly.setSize(x, y);

    const splats: Mesh = this.spark;
    const { material } = splats;
    const { background } = scene;
    splats.material = this.fromFront;
    // 背景は、粒を重ね終えてから足す
    scene.background = null;
    renderer.setRenderTarget(picture);
    renderer.render(scene, camera);
    splats.material = material;
    scene.background = background;

    renderer.setRenderTarget(null);
    this.finishing.render(renderer);
  }

  dispose(): void {
    this.picture.dispose();
    this.depthOnly.dispose();
    this.fromFront.dispose();
    for (const quad of [this.closing, this.finishing]) {
      quad.material.dispose();
      quad.dispose();
    }
  }
}

/** 奥から順に並んだ粒を、手前から読むように、ライブラリのシェーダーを変える。 */
export function countFromNearest(vertexShader: string): string {
  const slot = "(nearestSlot - gl_InstanceID)";
  return `uniform int nearestSlot;\n${vertexShader.replaceAll("gl_InstanceID", slot)}`;
}

/** 埋まった画素の奥行きを一番手前にして、このあとの粒を塗らせない。 */
function closeFullPixels(picture: { value: unknown }): RawShaderMaterial {
  return new RawShaderMaterial({
    glslVersion: GLSL3,
    uniforms: { picture },
    vertexShader: `
      in vec3 position;
      void main() {
        gl_Position = vec4(position.xy, -1.0, 1.0);
      }`,
    fragmentShader: `
      precision highp float;
      uniform sampler2D picture;
      out vec4 unused;
      void main() {
        float alpha = texelFetch(picture, ivec2(gl_FragCoord.xy), 0).a;
        if (alpha < ${FULL_ALPHA}) discard;
        unused = vec4(0.0);
      }`,
    blending: NoBlending,
    colorWrite: false,
  });
}

/** 描き終えた絵を、背景の色に重ねる。 */
function putOnBackground(
  picture: { value: unknown },
  background: Color,
): RawShaderMaterial {
  return new RawShaderMaterial({
    glslVersion: GLSL3,
    uniforms: { picture, background: { value: background } },
    vertexShader: `
      in vec3 position;
      void main() {
        gl_Position = vec4(position.xy, 0.0, 1.0);
      }`,
    fragmentShader: `
      precision highp float;
      uniform sampler2D picture;
      uniform vec3 background;
      out vec4 color;
      void main() {
        vec4 splats = texelFetch(picture, ivec2(gl_FragCoord.xy), 0);
        color = vec4(splats.rgb + background * (1.0 - splats.a), 1.0);
      }`,
    blending: NoBlending,
    depthTest: false,
    depthWrite: false,
  });
}
