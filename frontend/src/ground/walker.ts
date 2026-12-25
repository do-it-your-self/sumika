import {
  type Viewpoint,
  type WalkInput,
  walk,
} from "../house-viewer/viewpoint";
import type { KeepInside } from "../walk-area/keep-inside";
import type { GroundMap } from "./ground-map";

/** 足をそのまま踏み出せる段の高さ（メートル） */
const MAX_STEP = 0.35;
/** ひと足で下りられる高さ（メートル） */
const MAX_DROP = 1;
/** 面の無い所を、同じ高さのまま渡れる長さ（メートル）。スキャンの穴に落ちないようにする */
const MAX_GAP = 0.5;
/** 穴より広く面が無いときに、次に立つ面を探す高さ（メートル） */
const FAR_UP = 1.5;
const FAR_DOWN = 4;
/** 移った先で、目から足もとの面までに、少なくとも空いている長さ（メートル） */
const MIN_EYE_HEIGHT = 0.5;
/** 足もとの面を確かめる間隔（メートル） */
const CHECK_INTERVAL = 0.05;
/** 会社が決めた床や階段の高さと、面の高さの違いを、段とみなす大きさ（メートル） */
const MAX_OFF_FLOOR = 0.5;
/** 目の高さが、足もとの面に追いつく速さ。1 秒に、残りの何倍進むか */
const FOLLOW_RATE = 12;
/** 追いつく速さの上限（メートル毎秒） */
const MAX_FOLLOW_SPEED = 5;
/** 残りがこれより短ければ、着いたとみなす（メートル） */
const ARRIVED = 0.001;

interface WalkerOptions {
  ground: Pick<GroundMap, "findGround">;
  /** 歩ける範囲にとどめる。無ければ、どこでも歩ける */
  keepInside?: KeepInside;
}

/**
 * 足もとの面に立って歩く人。床や段、階段の高さに合わせて、目の高さを滑らかに変える。
 * 写真を撮った所などへ移ったときは、歩き始めるまで、移った先の高さのまま見せる。
 */
export class Walker {
  /** 前に返した視点 */
  private shown?: Viewpoint;
  /** 歩ける範囲だけで決めた視点。段や家具の高さを含まない */
  private path?: Viewpoint;
  /** 足もとの面の高さ。まだ歩いていなければ無い */
  private feet?: number;
  /** 面の無い所を進んだ長さ */
  private gap = 0;

  constructor(private readonly options: WalkerOptions) {}

  /** at へ移り、歩く前から、足もとの面に立つ。 */
  stand(at: Viewpoint, eyeHeight: number): void {
    this.arrive(at);
    this.feet = this.findBelow(at, eyeHeight);
  }

  /** from から seconds 秒だけ進んだ視点。何も変わらなければ、from をそのまま返す。 */
  step(
    from: Viewpoint,
    input: WalkInput,
    seconds: number,
    eyeHeight: number,
  ): Viewpoint {
    if (!this.shown || !isSamePlace(from, this.shown)) {
      this.arrive(from);
    }
    const { yaw, pitch } = from;
    const path = { ...(this.path ?? from), yaw, pitch };
    const turned = walk(from, input, seconds);
    let walked = path;
    if (turned.x !== from.x || turned.z !== from.z) {
      walked = { ...turned, y: path.y };
      const { keepInside } = this.options;
      if (keepInside) walked = keepInside(path, walked, eyeHeight);
      this.feet = this.follow(path, walked, eyeHeight);
    }
    this.path = walked;

    const { x, z } = walked;
    const y = this.settle(from.y, seconds, eyeHeight);
    let next = turned;
    if (x !== turned.x || y !== turned.y || z !== turned.z) {
      next = { ...turned, x, y, z };
    }
    this.shown = next;
    return next;
  }

  private arrive(at: Viewpoint): void {
    this.shown = at;
    this.path = at;
    this.feet = undefined;
    this.gap = 0;
  }

  /** 移った先の足もとの面。目の高さは、選んだ高さと違うことがあるので、目の下を探す。 */
  private findBelow({ x, y, z }: Viewpoint, eyeHeight: number): number {
    const { ground } = this.options;
    const found = ground.findGround(x, z, y - FAR_DOWN, y - MIN_EYE_HEIGHT);
    return found ?? y - eyeHeight;
  }

  /** from から to まで進んだときの、足もとの面の高さ。 */
  private follow(from: Viewpoint, to: Viewpoint, eyeHeight: number): number {
    const dx = to.x - from.x;
    const dz = to.z - from.z;
    const dy = to.y - from.y;
    const count = Math.ceil(Math.hypot(dx, dz) / CHECK_INTERVAL);
    let feet = this.feet ?? this.findBelow(from, eyeHeight);
    for (let i = 1; i <= count; i += 1) {
      const x = from.x + (dx * i) / count;
      const z = from.z + (dz * i) / count;
      if (this.options.keepInside) {
        feet = this.findOnFloor(x, z, from.y + (dy * i) / count - eyeHeight);
      } else {
        feet = this.findNext(x, z, feet, Math.hypot(dx, dz) / count);
      }
    }
    return feet;
  }

  /** 会社が決めた床や階段の上での、足もとの面。面が見つからなければ、決めた高さに立つ。 */
  private findOnFloor(x: number, z: number, floor: number): number {
    const found = this.options.ground.findGround(
      x,
      z,
      floor - MAX_OFF_FLOOR,
      floor + MAX_STEP,
    );
    return found ?? floor;
  }

  /** feet の高さから踏み出した先の、足もとの面。 */
  private findNext(
    x: number,
    z: number,
    feet: number,
    distance: number,
  ): number {
    const { ground } = this.options;
    const near = ground.findGround(x, z, feet - MAX_DROP, feet + MAX_STEP);
    if (near !== null) {
      this.gap = 0;
      return near;
    }
    this.gap += distance;
    if (this.gap <= MAX_GAP) return feet;
    const far = ground.findGround(x, z, feet - FAR_DOWN, feet + FAR_UP);
    if (far !== null) this.gap = 0;
    return far ?? feet;
  }

  /** 目を、足もとの面から eyeHeight の高さへ、滑らかに近づける。 */
  private settle(y: number, seconds: number, eyeHeight: number): number {
    if (this.feet === undefined) return y;
    const rest = this.feet + eyeHeight - y;
    if (Math.abs(rest) <= ARRIVED) return y + rest;
    const share = 1 - Math.exp(-FOLLOW_RATE * seconds);
    const limit = MAX_FOLLOW_SPEED * seconds;
    return y + Math.max(-limit, Math.min(limit, rest * share));
  }
}

function isSamePlace(a: Viewpoint, b: Viewpoint): boolean {
  return a.x === b.x && a.y === b.y && a.z === b.z;
}
