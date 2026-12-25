interface StepListProps {
  names: string[];
  /** 今の歩が、何番目か */
  current: number;
}

/** 入力の歩の名前。今の歩までに、色を付ける。 */
export function StepList({ names, current }: StepListProps) {
  return (
    <ol
      aria-label="入力の順番"
      className="grid grid-cols-4 gap-2 text-foreground/70 text-xs sm:text-sm"
    >
      {names.map((name, index) => {
        let now: "step" | undefined;
        if (index === current) now = "step";
        return (
          <li
            key={name}
            aria-current={now}
            data-reached={index <= current}
            className="break-keep border-line border-t-4 pt-2 aria-[current=step]:text-foreground data-[reached=true]:border-accent"
          >
            {name}
          </li>
        );
      })}
    </ol>
  );
}
