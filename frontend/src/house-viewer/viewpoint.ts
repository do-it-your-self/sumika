/** 家の中での視点。長さはメートル、角度はラジアン、y が上。 */
export interface Viewpoint {
  x: number;
  y: number;
  z: number;
  /** 左右の向き。0 で -z を向き、左へ回ると増える */
  yaw: number;
  /** 上下の向き。0 で水平、見上げると増える */
  pitch: number;
}

/** 歩く操作。1 でふつうの速さ、-1 で逆向き。 */
export interface WalkInput {
  forward: number;
  right: number;
  /** 左へ回る */
  turn: number;
  /** 走る。前へ進むときだけ速くなる */
  isRunning?: boolean;
}

export const STANDING_STILL: WalkInput = { forward: 0, right: 0, turn: 0 };

/** いくつかの操作を 1 つに合わせる。 */
export function combineInputs(inputs: Iterable<Partial<WalkInput>>): WalkInput {
  const combined = { ...STANDING_STILL };
  for (const { forward = 0, right = 0, turn = 0, isRunning } of inputs) {
    combined.forward += forward;
    combined.right += right;
    combined.turn += turn;
    if (isRunning) combined.isRunning = true;
  }
  return combined;
}

/** 1 秒に歩く長さ */
export const WALK_SPEED = 2.1;
/** 走るとき、前へ進む速さを何倍にするか */
const RUN_SCALE = 2;
/** 1 秒に回る角度 */
const TURN_SPEED = Math.PI / 2;
const MAX_PITCH = (80 / 180) * Math.PI;

/** 今の視点から、seconds 秒だけ歩いた視点。止まっていれば from をそのまま返す。 */
export function walk(
  from: Viewpoint,
  input: WalkInput,
  seconds: number,
): Viewpoint {
  const { forward, right, turn, isRunning } = input;
  if (forward === 0 && right === 0 && turn === 0) return from;

  const yaw = from.yaw + turn * TURN_SPEED * seconds;
  // 斜めに歩いても速くならないように、向きの長さを 1 までに抑える
  const length = Math.max(1, Math.hypot(forward, right));
  const step = (WALK_SPEED * seconds) / length;
  let ahead = forward * step;
  if (isRunning && forward > 0) ahead *= RUN_SCALE;
  const aside = right * step;
  return {
    ...from,
    x: from.x + aside * Math.cos(yaw) - ahead * Math.sin(yaw),
    z: from.z - (aside * Math.sin(yaw) + ahead * Math.cos(yaw)),
    yaw,
  };
}

interface Position {
  x: number;
  y: number;
  z: number;
}

/** from に立って、target を真ん中に見る視点。 */
export function lookAt({ x, y, z }: Position, target: Position): Viewpoint {
  const right = target.x - x;
  const up = target.y - y;
  const back = target.z - z;
  const level = { x, y, z, yaw: Math.atan2(-right, -back), pitch: 0 };
  return look(level, 0, Math.atan2(up, Math.hypot(right, back)));
}

/** 左へ yaw、上へ pitch だけ向きを変えた視点。真上と真下の手前で止める。 */
export function look(from: Viewpoint, yaw: number, pitch: number): Viewpoint {
  const tilted = Math.min(MAX_PITCH, Math.max(-MAX_PITCH, from.pitch + pitch));
  return { ...from, yaw: from.yaw + yaw, pitch: tilted };
}
