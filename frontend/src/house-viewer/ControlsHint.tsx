interface ControlsHintProps {
  hasWalked: boolean;
  hasLooked: boolean;
  /** マウスを捕まえているか */
  isCaptured: boolean;
  /** 捕まえたマウスを、放したことがある */
  hasReleased: boolean;
}

/** 操作の案内。試した操作の案内は消す。マウスを放している間は、見回し方をいつも出す。 */
export function ControlsHint(props: ControlsHintProps) {
  const hints = chooseHints(props);
  if (hints.length === 0) return null;
  return (
    <div className="col-start-2 flex gap-6 rounded-full bg-panel px-5 py-2.5 text-sm">
      {hints.map((hint) => (
        <span key={hint}>{hint}</span>
      ))}
    </div>
  );
}

function chooseHints({
  hasWalked,
  hasLooked,
  isCaptured,
  hasReleased,
}: ControlsHintProps): string[] {
  if (window.matchMedia("(pointer: coarse)").matches) {
    if (hasWalked && hasLooked) return [];
    return ["ドラッグで見回す"];
  }
  const hints: string[] = [];
  if (!hasWalked) hints.push("矢印キーで歩く", "Shift を押すと速く進む");
  if (!isCaptured) hints.push("家の中を押すとマウスで見回せる");
  else if (!hasReleased) hints.push("Esc か Alt でマウスを放す");
  return hints;
}
