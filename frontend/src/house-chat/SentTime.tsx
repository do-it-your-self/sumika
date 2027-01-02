import { describeTime } from "../describe-time";

/** 質問した日時と、答えた日時。 */
export function SentTime({ time }: { time: string }) {
  return (
    <time dateTime={time} className="text-foreground/70 text-xs">
      {describeTime(time)}
    </time>
  );
}
