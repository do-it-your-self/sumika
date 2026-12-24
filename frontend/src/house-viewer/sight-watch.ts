import type { HousePoint } from "./splat-scene";

/** 続けて調べるときに空ける時間（ミリ秒）。歩いている間の描画を重くしない */
const CHECK_INTERVAL = 100;

interface Position {
  x: number;
  y: number;
  z: number;
}

interface Watched {
  point: HousePoint;
  needsCheck: () => boolean;
  onChange: (isVisible: boolean) => void;
  /** 最後に調べたときの、見る人の位置 */
  checkedFrom?: Position;
}

/**
 * 家の中の点が、手前の壁などに隠れずに見えるかを調べ続ける。
 * 1 点を調べるのにも家を描く手間がかかるので、時間を空けて 1 点ずつ調べる。
 */
export class SightWatch {
  // 調べた点は後ろへ回し、どの点にも順番が来るようにする
  private queue: Watched[] = [];
  private isChecking = false;
  private nextCheckAt = 0;

  constructor(
    private readonly isVisible: (point: HousePoint) => Promise<boolean>,
  ) {}

  /**
   * point が見えるかを、調べるたびに onChange で知らせる。needsCheck が false を返す
   * 間は調べない。返した関数で止める。
   */
  add(
    point: HousePoint,
    needsCheck: () => boolean,
    onChange: (isVisible: boolean) => void,
  ): () => void {
    const watched = { point, needsCheck, onChange };
    this.queue.push(watched);
    return () => {
      this.queue = this.queue.filter((other) => other !== watched);
    };
  }

  /** eye から見て、まだ調べていない点があれば、1 つ調べる。 */
  update(eye: Position, now: number): void {
    if (this.isChecking || now < this.nextCheckAt) return;
    const next = this.queue.find(
      ({ needsCheck, checkedFrom }) =>
        !isSamePosition(eye, checkedFrom) && needsCheck(),
    );
    if (!next) return;

    this.queue = [...this.queue.filter((other) => other !== next), next];
    this.nextCheckAt = now + CHECK_INTERVAL;
    void this.check(next, { x: eye.x, y: eye.y, z: eye.z });
  }

  private async check(watched: Watched, eye: Position): Promise<void> {
    this.isChecking = true;
    try {
      const isVisible = await this.isVisible(watched.point);
      watched.checkedFrom = eye;
      if (this.queue.includes(watched)) watched.onChange(isVisible);
    } catch {
      // GPU のリセットなどで調べられなかった点は、もう一度調べる
    } finally {
      this.isChecking = false;
    }
  }
}

function isSamePosition(a: Position, b: Position | undefined): boolean {
  return a.x === b?.x && a.y === b.y && a.z === b.z;
}
