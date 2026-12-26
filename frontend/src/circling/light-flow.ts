/**
 * 囲んだ所に流す光の、色と動き。囲みのどの部分も、この 3 つの関数で光らせて、色合いと動きをそろえる。
 * at は、画面の上の位置（ScreenPoint と同じ）。seconds は、流れ始めてからの秒数。
 */
export const LIGHT_FLOW = `
  uniform float seconds;

  const vec3 COLORS[6] = vec3[6](
    vec3(0.18, 0.56, 1.00),
    vec3(0.52, 0.36, 1.00),
    vec3(0.93, 0.30, 0.78),
    vec3(1.00, 0.52, 0.30),
    vec3(0.95, 0.32, 0.66),
    vec3(0.45, 0.38, 1.00)
  );

  // 青、紫、桃、橙の帯が、ゆるく波打ちながら、画面を斜めに流れる
  vec3 lightColor(vec2 at) {
    float wave = 0.09 * sin(at.y * 9.0 + seconds * 0.9)
      + 0.06 * sin(at.x * 13.0 - seconds * 0.7);
    float place = fract(at.x * 0.9 + at.y * 0.6 + wave - seconds * 0.16) * 6.0;
    int from = int(place) % 6;
    return mix(COLORS[from], COLORS[(from + 1) % 6], smoothstep(0.0, 1.0, fract(place)));
  }

  // 光の強い所。phase が 1 進むごとに 1 つあり、phase の大きい方へ流れる。0 から 1
  float lightPeak(float phase) {
    float wave = 0.5 + 0.5 * cos(6.2831853 * (phase - seconds * 0.45));
    return wave * wave * wave;
  }

  // 面の上を、色と同じ向きと速さで通る、幅の広い鈍い光沢。0 から 1
  float lightSheen(vec2 at) {
    float bend = 0.05 * sin(at.y * 7.0 + seconds * 0.5);
    float place = at.x * 0.9 + at.y * 0.6 + bend - seconds * 0.16;
    float wave = 0.5 + 0.5 * cos(6.2831853 * place * 2.0);
    return wave * wave;
  }
`;
