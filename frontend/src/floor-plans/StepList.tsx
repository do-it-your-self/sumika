interface StepListProps {
  names: string[];
  /** 今の手順が、何番目か。0 から数える */
  current: number;
}

/** ウィザードの手順と、今どこにいるか。 */
export function StepList({ names, current }: StepListProps) {
  return (
    <ol
      aria-label="手順"
      className="flex flex-wrap gap-x-6 gap-y-2 text-foreground/70 text-sm"
    >
      {names.map((name, index) => (
        <li
          key={name}
          aria-current={index === current && "step"}
          className="aria-[current=step]:text-accent aria-[current=step]:underline aria-[current=step]:underline-offset-8"
        >
          {index + 1}. {name}
        </li>
      ))}
    </ol>
  );
}
